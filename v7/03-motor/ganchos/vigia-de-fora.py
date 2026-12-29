#!/usr/bin/env python3
"""O vigia de fora da conversa (Camada 4, o ritmo): o sistema o roda a cada `vigia_de_fora_intervalo`, com a conversa do ATLAS
aberta ou fechada, em qualquer programa de agentes. É a lei "Vigia de saúde" com um canal que não depende de conversa.

A cada vez ele:
1. confere as quedas com os mesmos detectores da trava e do relógio (registro_de_cronos.py): um CRONOS que trabalhava numa
   conversa que fechou (queda na hora), um CRONOS sem sinal por `silencio_max`, um agente travado por `travado_max` e o
   trabalho parado no meio de um quadro sem CRONOS vivo;
2. confere se o time espera o dono (a primeira linha de um quadro diz "esperando o dono");
3. a cada fato novo, avisa o dono pela notificação do sistema e abre o painel do dono (`.delta-11/painel/painel.html`, o
   "Centro de comando") (cada fato, uma vez; a espera do dono só com a conversa do ATLAS parada, para não atropelá-lo; o
   painel, uma vez a cada 8 horas, como na conversa: a aba aberta mostra os fatos seguintes sozinha);
4. grava o sinal de vida dele (`vivos/vigia/sinal.json`) e refaz os arquivos do painel (painel.py: traduz o quadro, sem nenhum
   agente escrever nada a mais), com as medidas (o gasto e o peso) que ele acabou de fazer.
   Um detector, as medidas ou o painel que falham ficam anotados no sinal e não calam o resto.

Não religa nada nem escreve no quadro: quem põe outro agente no lugar é o ATLAS, na conversa. Uso (o instalador o liga):

    python3 -I -B .claude/hooks/delta-11/vigia-de-fora.py <programa> <pasta do produto> [--sem-aviso]
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import motor  # noqa: E402
import painel  # noqa: E402

SINAL = AQUI / "vivos" / "vigia" / "sinal.json"  # fora de vivos/*.json, que são os registros de CRONOS
FECHADAS = ("selad", "encerrad", "feit")


def ler(arquivo: Path) -> str:
    try:
        return arquivo.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def fechado(raiz: Path, quadro: str) -> bool:
    situacao = situacao_de(raiz / ".delta-11" / "quadro" / quadro)
    return situacao.startswith(FECHADAS) or bool(re.match(r"parada\b", situacao))


def quedas(reg, raiz: Path) -> dict[str, str]:
    """Cada queda de agora, pela chave (o mesmo fato tem sempre a mesma chave, para avisar uma vez só) e pela frase ao dono."""
    achadas: dict[str, str] = {}
    registros = [r for r in reg.registros() if r.get("trabalhando") and not reg.velho(r)]
    # Um CRONOS novo vivo no mesmo quadro: a queda do anterior já foi tratada (08/12: os alertas de queda ficavam com o CRONOS novo trabalhando).
    vivos = {r.get("quadro") for r in registros if reg.conversa_roda(r) and reg.ativo(r)}
    for r in registros:
        quadro = r.get("quadro") or "?"
        if fechado(raiz, quadro):  # só o quadro fechado tira a queda: um CRONOS que cai antes de escrever o quadro também caiu
            continue
        if quadro in vivos and not (reg.conversa_roda(r) and reg.ativo(r)):
            continue
        agente = str(r.get("agente") or r.get("tarefa") or "?")
        chave = f"queda:{agente}:{r.get('inicio_da_vez') or r.get('mudou') or 0}"  # a mesma vez do mesmo CRONOS: um aviso só, caia como cair
        if not reg.conversa_roda(r):
            achadas[chave] = (
                f"A conversa do time fechou com o CRONOS de {quadro} trabalhando: o trabalho parou. Abra a conversa e peça ao ATLAS para retomar.")
        elif not reg.ativo(r) and reg.como_parou(r):
            achadas[chave] = (f"O CRONOS de {quadro} {reg.como_parou(r)} e ninguém seguiu no lugar. Quando der (o limite de uso ou o saldo de volta, se foi "
                              "isso), abra a conversa e peça ao ATLAS para retomar.")
        elif not reg.ativo(r):
            achadas[chave] = (
                f"O CRONOS de {quadro} está sem dar sinal há mais de {reg.mapa()['silencio_max_minutos']} minutos: caiu. O ATLAS põe outro no lugar.")
        else:
            for linha in reg.travados(r, raiz):  # o CRONOS está vivo: é ele quem põe outro agente no lugar (e fecha a linha dele, no quadro)
                nome = linha.rpartition("/")[2].removesuffix(".md")
                da_linha = linha.partition("/")[0]
                onde = f"na {painel.palavras_do_dono(da_linha)}" if painel.QUADRO_DE_EQUIPE.fullmatch(da_linha) else f"em {quadro}"
                achadas[f"travado:{linha}:{int((raiz / '.delta-11' / 'quadro' / linha).stat().st_mtime)}"] = (
                    f"Um agente caiu {onde} ({nome}): a anotação dele diz que trabalha, mas não muda há mais de "
                    f"{reg.mapa()['travado_max_minutos']} minutos. O CRONOS põe outro no lugar; você não precisa fazer nada.")
    for frase in reg.parados_no_meio(raiz):
        if "sem nenhum CRONOS vivo" in frase:
            quadro, nomes = frase.split(" dizem trabalhando", 1)[0].split(": ", 1)
            paradas = [raiz / ".delta-11" / "quadro" / quadro / "linhas" / nome for nome in nomes.split(", ")]
            quando = max((int(l.stat().st_mtime) for l in paradas if l.is_file()), default=0)  # só as linhas paradas: outra que anda não é fato novo
            achadas[f"parado:{frase}:{quando}"] = f"Trabalho parado no meio: {painel.palavras_do_dono(frase)}. Abra a conversa e peça ao ATLAS para retomar."
    return achadas


def situacao_de(pasta: Path) -> str:
    for linha in ler(pasta / "quadro.md").splitlines():
        m = re.match(r"\s*[*_]*situa[cç][aã]o[*_]*\s*:\s*(.+)", linha, re.IGNORECASE)
        if m:
            return m.group(1).strip(" *_").lower()
    return ""


def conversa_aberta(raiz: Path, reg) -> bool:
    """A conversa do ATLAS mexeu há menos de `silencio_max` (Mac acordado): ele mesmo está falando com o dono, e o vigia não o atropela.
    Vale para o Claude Code e o Codex; de um programa cujas conversas o motor não acha, conta como fechada (melhor um aviso a mais que um a menos)."""
    import medidas
    pasta = medidas.pasta_das_conversas(raiz)
    datas = [c.stat().st_mtime for c in pasta.glob("*.jsonl")] if pasta else []
    datas.append(medidas.conversa_do_codex_mudou_em(raiz))  # o ATLAS também pode estar no Codex
    return max(datas) > 0 and reg.acordado_desde(max(datas)) < int(reg.mapa()["silencio_max_minutos"]) * 60


def esperas_do_dono(raiz: Path) -> dict[str, str]:
    """O time esperando o dono: a chave é o quadro e o texto da espera (mexer no quadro sem mudar a espera não avisa de novo)."""
    achadas = {}
    quadro = raiz / ".delta-11" / "quadro"
    for pasta in sorted(p for p in quadro.iterdir() if p.is_dir()) if quadro.is_dir() else []:
        situacao = situacao_de(pasta)
        if situacao.startswith("esperando o dono"):
            onde = f"na {painel.palavras_do_dono(pasta.name)}" if painel.QUADRO_DE_EQUIPE.fullmatch(pasta.name) else f"em {pasta.name}"
            achadas[f"dono:{pasta.name}:{situacao}"] = f"O time espera você {onde}: abra a conversa do ATLAS para responder."
    return achadas


def main(args: list[str]) -> int:
    sem_aviso = "--sem-aviso" in args
    args = [a for a in args if a != "--sem-aviso"]
    if len(args) != 2:
        print(__doc__)
        return 2
    motor.PROGRAMA_DITO = args[0]
    raiz = Path(args[1])
    if not (raiz / ".delta-11" / "motor" / "VERSAO").is_file():
        print(f"{raiz} não tem o Delta-11 instalado: nada a vigiar.")
        return 1
    import registro_de_cronos as reg
    import medidas as medidor
    gaveta = motor.gaveta_do_sistema()
    falhas: list[str] = []

    def tentar(nome, funcao, padrao):  # um detector ou o painel que falha não cala os outros nem o aviso
        try:
            return funcao()
        except Exception as erro:
            falhas.append(f"{nome}: {type(erro).__name__}: {erro}")
            return padrao

    tentar("sono", reg.anotar_sono, None)
    agora = time.time()
    try:
        anterior = json.loads(SINAL.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        anterior = {}
    avisados: dict = anterior.get("avisados", {})
    atuais = tentar("quedas", lambda: quedas(reg, raiz), {})
    esperas = tentar("esperas do dono", lambda: esperas_do_dono(raiz), {})
    if esperas and tentar("conversa aberta", lambda: conversa_aberta(raiz, reg), False):
        esperas = {}  # o ATLAS está na conversa com o dono: a espera fica para quando ela fechar
    atuais = {**atuais, **esperas}
    novos = {k: v for k, v in atuais.items() if k not in avisados}
    avisou = []
    if novos and not sem_aviso:
        avisar = getattr(gaveta, "avisar_o_dono", None)
        titulo = f"Delta-11 · {raiz.name}"
        notificou = [chave for chave, frase in novos.items() if avisar and avisar(titulo, frase)]
        aberta = tentar("painel", lambda: painel.gravar(raiz, atuais, agora), None)  # o painel já com o fato: é ele que abre
        abriu = tentar("abrir", lambda: painel.abrir_se_nao_abriu_ha_pouco(aberta, gaveta), False)
        avisou = list(novos) if abriu else notificou  # o painel aberto também é aviso: com ele, cada fato conta como dado (sem abrir aba a cada vez)
    for chave in (novos if sem_aviso else avisou):
        avisados[chave] = agora
    avisados = {k: v for k, v in avisados.items() if agora - v < 30 * 24 * 3600}  # um mês de memória basta
    medidas = tentar("medidas", lambda: medidor.medir(raiz), {})
    tentar("painel", lambda: painel.gravar(raiz, atuais, agora, medidas), None)
    SINAL.parent.mkdir(parents=True, exist_ok=True)
    provisorio = SINAL.with_name(f".vigia-{os.getpid()}.tmp")
    provisorio.write_text(json.dumps({"quando": agora, "quedas": list(atuais.values()), "avisados": avisados, "falhas": falhas,
                                      "avisou_agora": [novos[k] for k in avisou]}, ensure_ascii=False), encoding="utf-8")
    os.replace(provisorio, SINAL)
    for falha in falhas:
        print(f"falha: {falha}", file=sys.stderr)
    for chave in avisou:
        print(f"avisou: {novos[chave]}")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema (o Windows escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
