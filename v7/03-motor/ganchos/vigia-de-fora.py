#!/usr/bin/env python3
"""O vigia de fora da conversa (Camada 4, o ritmo): o sistema o roda a cada `vigia_de_fora_intervalo`, com a conversa do ATLAS
aberta ou fechada, em qualquer programa de agentes. É a lei "Vigia de saúde" com um canal que não depende de conversa.

A cada vez ele:
1. confere as quedas com os mesmos detectores da trava e do relógio (registro_de_cronos.py): um CRONOS que trabalhava numa
   conversa que fechou (queda na hora), um CRONOS sem sinal por `silencio_max`, um agente travado por `travado_max` e o
   trabalho parado no meio de um quadro sem CRONOS vivo;
2. confere se o time espera o dono (a primeira linha de um quadro diz "esperando o dono");
3. a cada fato novo, avisa o dono pela notificação do sistema e abre o painel do dono (`.delta-11/painel/painel.html`, o
   "Centro de comando"; num produto ainda sem ele, a página de estado) (cada fato, uma vez; a espera do dono só com a
   conversa do ATLAS parada, para não atropelá-lo; o painel, uma vez a cada 8 horas, como na conversa: a aba aberta
   mostra os fatos seguintes sozinha);
4. grava o sinal de vida dele (`vivos/vigia/sinal.json`), refaz os arquivos do painel (painel.py: traduz o quadro, sem nenhum
   agente escrever nada a mais) e a página de estado (`.delta-11/estado.html`, que continua sendo gravada, mas não abre mais).
   Um detector, as medidas, o painel ou a página que falham ficam anotados no sinal e não calam o resto.

Não religa nada nem escreve no quadro: quem põe outro agente no lugar é o ATLAS, na conversa. Uso (o instalador o liga):

    python3 -I -B .claude/hooks/delta-11/vigia-de-fora.py <programa> <pasta do produto> [--sem-aviso]
"""
from __future__ import annotations

import html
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
NOMES_DAS_CAMADAS = {1: "Luz", 2: "Regras", 3: "Semente", 4: "Ritmo", 5: "Habitantes", 6: "Consciência do todo", 7: "Centro"}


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
    vivos = {r.get("quadro") for r in registros if reg.roda(r.get("pid", 0), r.get("motor", ""), r.get("sessao", "")) and reg.ativo(r)}
    for r in registros:
        quadro = r.get("quadro") or "?"
        if fechado(raiz, quadro):  # só o quadro fechado tira a queda: um CRONOS que cai antes de escrever o quadro também caiu
            continue
        if quadro in vivos and not (reg.roda(r.get("pid", 0), r.get("motor", ""), r.get("sessao", "")) and reg.ativo(r)):
            continue
        agente = str(r.get("agente") or r.get("tarefa") or "?")
        chave = f"queda:{agente}:{r.get('inicio_da_vez') or r.get('mudou') or 0}"  # a mesma vez do mesmo CRONOS: um aviso só, caia como cair
        if not reg.roda(r.get("pid", 0), r.get("motor", ""), r.get("sessao", "")):
            achadas[chave] = (
                f"A conversa do time fechou com o CRONOS de {quadro} trabalhando: o trabalho parou. Abra a conversa e peça ao ATLAS para retomar.")
        elif not reg.ativo(r):
            achadas[chave] = (
                f"O CRONOS de {quadro} está sem dar sinal há mais de {reg.mapa()['silencio_max_minutos']} minutos: caiu. O ATLAS põe outro no lugar.")
        else:
            for linha in reg.travados(r, raiz):
                achadas[f"travado:{linha}:{int((raiz / '.delta-11' / 'quadro' / linha).stat().st_mtime)}"] = (
                    f"Um agente está travado em {linha}: dá sinal mas não avança há mais de {reg.mapa()['travado_max_minutos']} minutos.")
    for frase in reg.parados_no_meio(raiz):
        if "sem nenhum CRONOS vivo" in frase:
            quadro, nomes = frase.split(" dizem trabalhando", 1)[0].split(": ", 1)
            paradas = [raiz / ".delta-11" / "quadro" / quadro / "linhas" / nome for nome in nomes.split(", ")]
            quando = max((int(l.stat().st_mtime) for l in paradas if l.is_file()), default=0)  # só as linhas paradas: outra que anda não é fato novo
            achadas[f"parado:{frase}:{quando}"] = f"Trabalho parado no meio: {frase}. Abra a conversa e peça ao ATLAS para retomar."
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
            achadas[f"dono:{pasta.name}:{situacao}"] = f"O time espera você em {pasta.name}: abra a conversa do ATLAS para responder."
    return achadas


def quem_trabalha(reg, raiz: Path) -> list[str]:
    nomes = []
    quadro = raiz / ".delta-11" / "quadro"
    for pasta in sorted(p for p in quadro.iterdir() if p.is_dir()) if quadro.is_dir() else []:
        if not reg.quadro_aberto(raiz, pasta.name):
            continue
        for linha in sorted((pasta / "linhas").glob("*.md")):
            if reg.trabalhando_na_linha(linha):
                nomes.append(f"{pasta.name}: {linha.stem}")
    return nomes


def milhar(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def pagina(raiz: Path, medidas: dict, atencao: list[str], trabalhando: list[str], agora: float) -> str:
    """A página de estado: em cima o que pede o dono, depois quem trabalha, o caminho das 7 camadas e as medidas. Lida em 30 s."""
    e = html.escape
    camadas = {c["camada"]: c for c in medidas.get("camadas", [])}
    caminho = []

    def da_camada(n: int) -> dict:  # a camada, um bloco que a inclui (`camada-1-2`) e as reaberturas dela (`camada-2-r1`): vale a mais nova
        nomes = []
        for nome in camadas:
            m = re.fullmatch(r"camada-(\d+)(?:-(\d+))?(?:-r(\d+))?", nome)
            if m and int(m.group(1)) <= n <= int(m.group(2) or m.group(1)):
                nomes.append((int(m.group(3) or 0), nome))
        if not nomes:
            return {}
        juntas = [camadas[nome] for _, nome in sorted(nomes)]
        ultima = dict(juntas[-1])
        ultima["minutos_de_trabalho"] = sum(c.get("minutos_de_trabalho") or 0 for c in juntas)
        ultima["selada"] = ultima.get("selada") or (not ultima.get("aberta") and any(c.get("selada") for c in juntas))
        return ultima

    for n in range(1, 8):
        c = da_camada(n)
        reabertas = [k for k in camadas if re.fullmatch(rf"camada-{n}-r\d+", k)]
        if c.get("selada"):
            marca, cor = "selada", "#1f7a3a"
        elif c.get("aberta"):
            marca, cor = "aberta agora", "#b26b00"
        else:
            marca, cor = "por abrir", "#777"
        extra = f" · reaberta {len(reabertas)}x" if reabertas else ""
        tempo = f" · {c['minutos_de_trabalho']} min de trabalho" if c.get("minutos_de_trabalho") else ""
        caminho.append(f'<li><b style="color:{cor}">{n}. {NOMES_DAS_CAMADAS[n]}</b>: {marca}{extra}{tempo}</li>')
    feitas = sum(1 for n in range(1, 8) if da_camada(n).get("selada"))
    gasto = medidas.get("gasto", {})
    if gasto.get("informado"):
        papeis = sorted(gasto["por_papel"].items(), key=lambda x: -x[1]["gasto"])
        linhas_gasto = "".join(f"<tr><td>{e(p)}</td><td>{v['vezes']}</td><td>US$ {v['gasto']:.2f}{' (há modelo sem preço)' if v.get('sem_preco') else ''}</td><td>{milhar(v['maior_carga_ao_nascer'])}</td></tr>"
                               for p, v in papeis)
        bloco_gasto = (f"<p>Estimativa pelo preço de tabela: <b>US$ {gasto['gasto_total']:.2f}</b> em {gasto['partidas']} agentes.</p>"
                       f"<table><tr><th>papel</th><th>vezes</th><th>gasto</th><th>carga ao nascer (tokens)</th></tr>{linhas_gasto}</table>")
    else:
        bloco_gasto = f"<p>Gasto: não informado ({e(gasto.get('motivo', ''))}).</p>"
    peso = medidas.get("peso", {})
    alerta = "".join(f'<li>{e(a)}</li>' for a in atencao) or "<li>Nada pede você agora.</li>"
    gente = "".join(f"<li>{e(t)}</li>" for t in trabalhando) or "<li>Ninguém trabalhando agora.</li>"
    cor_alerta = "#fde8e8" if atencao else "#e8f6ec"
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta http-equiv="refresh" content="60">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Delta-11 · {e(raiz.name)}</title>
<style>body{{font:16px/1.45 -apple-system,system-ui,sans-serif;max-width:760px;margin:24px auto;padding:0 16px;color:#222}}
h1{{font-size:22px;margin:0 0 4px}} .quando{{color:#666;font-size:13px}} section{{margin:18px 0}}
.atencao{{background:{cor_alerta};padding:10px 16px;border-radius:8px}} ul{{margin:6px 0;padding-left:20px}}
table{{border-collapse:collapse;font-size:14px}} td,th{{border-bottom:1px solid #ddd;padding:3px 10px;text-align:left}}</style></head><body>
<h1>{e(raiz.name)}</h1><div class="quando">Feita pelo vigia do Delta-11 às {time.strftime('%H:%M de %d/%m', time.localtime(agora))}; ela se atualiza sozinha. Programa: {e(medidas.get('programa') or '?')}.</div>
<section class="atencao"><b>O que pede você</b><ul>{alerta}</ul></section>
<section><b>Quem trabalha agora</b><ul>{gente}</ul></section>
<section><b>O caminho: {feitas} de 7 camadas seladas</b><ul>{''.join(caminho)}</ul></section>
<section><b>Peso</b><p>Palavras de processo: {milhar(peso.get('processo', 0))} · palavras do produto: {milhar(peso.get('produto', 0))}</p>{bloco_gasto}</section>
</body></html>"""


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

    def tentar(nome, funcao, padrao):  # um detector ou a página que falha não cala os outros nem o aviso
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
    destino = raiz / ".delta-11" / "estado.html"
    avisou = []
    if novos and not sem_aviso:
        avisar = getattr(gaveta, "avisar_o_dono", None)
        titulo = f"Delta-11 · {raiz.name}"
        notificou = [chave for chave, frase in novos.items() if avisar and avisar(titulo, frase)]
        tentar("página", lambda: destino.write_text(pagina(raiz, {}, list(atuais.values()), [], agora), encoding="utf-8"), None)  # a página já com o fato, antes de abrir
        do_painel = tentar("painel", lambda: painel.gravar(raiz, atuais, agora), None)  # o painel também, já com o fato: é ele que abre
        aberta = do_painel or destino
        abriu = tentar("abrir", lambda: painel.abrir_se_nao_abriu_ha_pouco(aberta, gaveta), False)
        avisou = list(novos) if abriu else notificou  # a página aberta também é aviso: com ela, cada fato conta como dado (sem abrir aba a cada vez)
    for chave in (novos if sem_aviso else avisou):
        avisados[chave] = agora
    avisados = {k: v for k, v in avisados.items() if agora - v < 30 * 24 * 3600}  # um mês de memória basta
    medidas = tentar("medidas", lambda: medidor.medir(raiz), {})
    trabalham = tentar("quem trabalha", lambda: quem_trabalha(reg, raiz), [])
    tentar("página", lambda: destino.write_text(pagina(raiz, medidas, list(atuais.values()), trabalham, agora), encoding="utf-8"), None)
    tentar("painel", lambda: painel.gravar(raiz, atuais, agora), None)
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
