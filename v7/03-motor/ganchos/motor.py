"""O tradutor do motor do Delta-11 v7: todo gancho lê por aqui o que o programa de agentes mandou.

Cada programa de agentes (o Claude Code e o Codex; depois o Kimi Code e o Kilo) avisa os ganchos do jeito dele. Um tradutor por
programa, em `motores/`, transforma o aviso no pedido comum, sempre do mesmo jeito; a trava, o relógio, o aviso de
abertura e o registro de CRONOS só conhecem o pedido comum. As regras (`lugares.json`, as rotas, a esteira) não citam
programa nenhum.

Qual programa: o dito na instalação, nunca adivinhado pelo evento. O instalador o grava em `.delta-11/motor/VERSAO`
(campo `motor`) e o escreve, à vista, no fim do comando de cada gancho: `python3 -B ".../trava.py" claude-code`. Sem
programa dito, ou com um que o motor não conhece, `ler()` recusa (SemPrograma), e a trava barra.

O pedido comum (um dicionário):
  motor               o programa ("claude-code")
  evento              "antes" (de uma ferramenta), "depois", "abertura" (da conversa), "inicio-de-agente", "fim-de-agente"
  papel               o agente que age, em minúsculas ("" na conversa sem papel)
  agente_id, sessao   o agente chamado e a conversa ("" quando o programa não diz)
  pasta               a pasta em que o pedido roda ("" quando o programa não diz)
  ferramenta, dados   a ferramenta e a entrada dela, com os nomes e o formato do Claude Code (Write, Edit, NotebookEdit,
                      Read, Grep, Glob, Bash, Agent, SendMessage, TaskStop)
  arquivos            todos os arquivos que a ação escreve (vazio quando ela não escreve)
  origem              na abertura: startup, resume, clear, compact ou fork
  conversa, conversa_do_agente   onde ficam as transcrições da conversa e do agente chamado
  chamada_assincrona  (opcional) o programa só chama agente em segundo plano (o Codex): a trava não confere `run_in_background`
  carimbo_de          (opcional) a ferramenta do servidor do Delta-11 que o pedido chama e os argumentos dela: o vigia a carimba (carimbo.py)
Um tradutor também pode ter: `guardar_entrada(texto)` (a captura dos eventos de verdade), `liberar(pedido, raiz)` (o que o vigia escreve
quando a trava libera) e `resposta_vazia()` (o que os outros ganchos escrevem quando não têm o que dizer).
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
# O nome dito na instalação → o arquivo do tradutor em motores/.
PROGRAMAS = {"claude-code": "claude_code", "codex": "codex"}
PROGRAMAS["kimi"] = "kimi_code"  # Etapa 2 — Kimi Code (o comando `kimi`): o tradutor mora em motores/kimi_code.py
PROGRAMAS["kilo"] = "kilo"  # Etapa 4 — Kilo Code (o comando `kilo`): o tradutor mora em motores/kilo.py
_tradutores: dict = {}


class SemPrograma(Exception):
    """O comando do gancho não diz o programa de agentes, ou diz um que o motor não conhece."""


class SemRaiz(Exception):
    """O programa de agentes não disse onde fica a pasta do produto."""


def gaveta_do_sistema():
    """A gaveta do sistema (sistemas/), carregada pelo caminho: ao lado dos ganchos (na pasta instalada) ou em 03-motor (na fonte).
    Ela sabe o que muda de um sistema para outro (os processos, o `ps`); este programa só pergunta."""
    for pasta in (AQUI, AQUI.parent):
        if (pasta / "sistemas" / "__init__.py").is_file():
            especificacao = importlib.util.spec_from_file_location("sistemas", pasta / "sistemas" / "__init__.py")
            modulo = importlib.util.module_from_spec(especificacao)
            especificacao.loader.exec_module(modulo)
            return modulo.gaveta()
    raise FileNotFoundError("falta a gaveta do sistema (sistemas/) ao lado dos ganchos: o motor do Delta-11 não está instalado por inteiro "
                            "(quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`).")


def tradutor_de(nome: str):
    if nome not in PROGRAMAS:
        raise SemPrograma(f"o comando deste gancho não diz qual programa de agentes o chamou (recebeu '{nome or 'nenhum'}'; o motor "
                          f"conhece: {', '.join(PROGRAMAS)}). O programa é dito na instalação, nunca adivinhado: sem ele, nada passa. "
                          "Quem mantém o Delta-11 reinstala o motor (`instalar.py --atualizar <pasta do produto>`).")
    if nome not in _tradutores:
        arquivo = AQUI / "motores" / f"{PROGRAMAS[nome]}.py"
        especificacao = importlib.util.spec_from_file_location(f"motor_{PROGRAMAS[nome]}", arquivo)
        modulo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)
        _tradutores[nome] = modulo
    return _tradutores[nome]


PROGRAMA_DITO = ""  # o servidor do Delta-11 não é um gancho (não recebe o programa no comando): ele o diz aqui; os ganchos não mexem


def programa() -> str:
    """O programa dito no comando do gancho: a palavra depois do nome do arquivo (ou o que o servidor do Delta-11 disse)."""
    return PROGRAMA_DITO or (sys.argv[1] if len(sys.argv) > 1 else "")


def tradutor():
    return tradutor_de(programa())


def traduzir(evento: dict, nome: str) -> dict:
    pedido = tradutor_de(nome).traduzir(evento)
    pedido["motor"] = nome
    return pedido


def em_utf8(fluxo) -> None:
    """A entrada e a saída dos ganchos são UTF-8 (o JSON do programa de agentes, as frases com acento), seja qual for o idioma do sistema;
    um fluxo que não sabe mudar (o de um teste) fica como está."""
    reconfigurar = getattr(fluxo, "reconfigure", None)
    if reconfigurar:
        reconfigurar(encoding="utf-8", errors=getattr(fluxo, "errors", None) or "strict")  # o tratamento de erro do fluxo não muda


def ler(aceita_vazio: bool = False) -> dict:
    """O pedido comum, lido da entrada do gancho. JSON quebrado: ValueError (a trava barra); entrada vazia só vale para
    quem aceita (o relógio, o aviso de abertura, o registro de CRONOS)."""
    nome = programa()
    tradutor_de(nome)  # sem programa conhecido, recusa antes de ler
    em_utf8(sys.stdin)
    em_utf8(sys.stdout)  # a resposta do gancho também (o aviso de abertura do Kimi e do Kilo sai em texto, com acento): no Windows o padrão do cano é cp1252
    texto = sys.stdin.read()
    guardar = getattr(tradutor_de(nome), "guardar_entrada", None)  # a captura dos eventos de verdade: só o tradutor que a tem, só com a variável ligada
    if guardar:
        guardar(texto)
    return traduzir(json.loads(texto or "{}") if aceita_vazio else json.loads(texto), nome)


def raiz(obrigatoria: bool = True) -> Path | None:
    """A pasta do produto, como o programa a diz (sem resolver atalhos). Sem ela: SemRaiz, ou None quando não é obrigatória."""
    try:
        achada = tradutor().raiz()
    except SemPrograma:
        if obrigatoria:
            raise
        return None
    if achada is None and obrigatoria:
        raise SemRaiz(tradutor().SEM_RAIZ)
    return achada


def barrar(texto: str) -> None:
    """Barra a ação: o motivo na saída de erros e o código 2 (os três programas aceitam; no Kilo, o complemento o troca por um erro)."""
    em_utf8(sys.stderr)
    print(texto, file=sys.stderr)
    sys.exit(2)


def avisar(texto: str) -> None:
    """O contexto extra que o agente recebe depois de cada ferramenta (o relógio)."""
    tradutor().avisar(texto)


def processo_do_motor() -> int:
    """O processo do programa de agentes que chamou o gancho (o da conversa); 0 se não achou."""
    return tradutor().processo_do_motor()


def liberar(pedido: dict, raiz_do_produto: Path) -> str | None:
    """O que o vigia escreve na saída quando a trava liberou o pedido (o carimbo do Codex); None quando o programa não tem o que dizer."""
    liberacao = getattr(tradutor(), "liberar", None)
    return liberacao(pedido, raiz_do_produto) if liberacao else None


def resposta_vazia() -> str:
    """O que um gancho sem nada a dizer escreve: nada (o Claude Code) ou `{}` (o SubagentStop do Codex exige JSON)."""
    vazia = getattr(tradutor(), "resposta_vazia", None)
    return vazia() if vazia else ""


def processo_vivo(pid: int, nome: str = "", sessao: str = "") -> bool:
    """O processo ainda roda e é do programa de agentes (a conversa não fechou). `nome` é o programa da conversa que gravou o registro (o campo `motor`):
    várias conversas, de programas diferentes, trabalham na mesma pasta ao mesmo tempo, e cada uma só se sabe viva pelo tradutor do programa dela.
    `sessao` é a conversa que gravou o registro: o tradutor do Codex a usa para olhar o arquivo dela (a data dele), porque só o número do processo não
    basta. De um programa que este motor não traduz, só se sabe se o processo existe: um processo de outro nome que reuse o número passa por vivo até a
    conversa ficar parada além de `silencio_max` (quem usa o registro também confere isso)."""
    if nome and nome != programa():
        if nome in PROGRAMAS:
            return tradutor_de(nome).processo_vivo(pid, sessao)
        return pid > 0 and gaveta_do_sistema().processo_existe(pid, False)
    return tradutor().processo_vivo(pid, sessao)


def pastas_privadas() -> list[Path]:
    """Onde o programa grava as conversas (o que cada agente viu, inclusive segredos e testes): ninguém as lê."""
    return tradutor().pastas_privadas()


def programa_da_instalacao(raiz_do_produto: Path) -> str:
    """O programa que o instalador gravou na VERSAO, para quem não é gancho (a caixa do produto não recebe o nome no comando)."""
    try:
        return str(json.loads((raiz_do_produto / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("motor") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def caches_liberados(principal: Path) -> list[Path]:
    """As pastas de cache das ferramentas (npm, pip...) em que o terminal grava, pelo tradutor do programa da instalação.
    Sem programa gravado na VERSAO, nenhuma: a caixa do produto só aperta."""
    nome = programa_da_instalacao(principal)
    return tradutor_de(nome).caches_liberados(principal) if nome in PROGRAMAS else []
