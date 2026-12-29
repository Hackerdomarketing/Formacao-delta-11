#!/usr/bin/env python3
"""Aviso de abertura da conversa (gancho de início de sessão do Delta-11 v7; roda ao abrir e ao retomar a conversa).

Conta ao ATLAS em que pé o produto está: cada camada ou pedido do quadro (uma pasta com `abertura.md` ou `quadro.md`)
com a situação escrita na primeira linha do quadro, há quantos minutos ele mudou, até quando espera (Camada 7), se um
CRONOS trabalha nele agora em outra conversa aberta, os avisos do alarme do produto e, enquanto `esteira-comandos.txt`
não tem `testar:` e `testes:`, que a esteira recusa tudo (e se a esteira própria do produto foi trocada). O que fazer com isso está nas
rotas do ATLAS. Nunca muda nada além de tirar do registro de CRONOS os de conversas que já fecharam.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import registro_de_cronos as reg  # noqa: E402
import motor  # noqa: E402

FECHADAS = ("selad", "encerrad", "feit")


def situacao_de(pasta: Path) -> str:
    quadro = pasta / "quadro.md"
    texto = quadro.read_text(encoding="utf-8") if quadro.is_file() else ""
    m = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto, re.IGNORECASE)
    return m.group(1).strip().strip("*_ ").lower() if m else "aberto (o quadro ainda não diz a situação)"


def de_fora(raiz: Path) -> tuple[list[str], set[str], list[str]]:
    """O que as leis que rodam fora deste computador deixaram no repositório remoto: correções (do SCOUT) e alarmes
    (devolve também os nomes dos alarmes de lá, com os resolvidos)."""
    git = lambda *a: subprocess.run(["git", "-C", str(raiz), *a], capture_output=True, text=True, encoding="utf-8", timeout=15)
    try:
        if git("rev-parse", "--abbrev-ref", "@{u}").returncode != 0:
            return [], set(), []
        git("fetch", "-q")
        novos = git("rev-list", "--count", "HEAD..@{u}").stdout.strip()
        remotos = {a.split("/")[-1] for a in git("ls-tree", "--name-only", "@{u}", ".delta-11/alarmes/").stdout.split()}
        mudados_la = {a.split("/")[-1] for a in git("diff", "--name-only", "HEAD...@{u}", "--", ".delta-11/alarmes/").stdout.split()}
        pedidos_la = {a.split("/")[-1] for a in git("ls-tree", "--name-only", "@{u}", ".delta-11/pedidos-das-leis/").stdout.split()}
        pedidos_aqui = {a.name for a in (raiz / ".delta-11" / "pedidos-das-leis").glob("*")} if (raiz / ".delta-11" / "pedidos-das-leis").is_dir() else set()
        locais = {a.name for a in (raiz / ".delta-11" / "alarmes").glob("*")} if (raiz / ".delta-11" / "alarmes").is_dir() else set()
    except (OSError, subprocess.SubprocessError):
        return ["- Não deu para olhar o repositório remoto agora."], set(), []
    saida = []
    if novos and novos != "0":
        saida.append(f"- O repositório remoto tem {novos} mudança(s) que ainda não estão aqui (por exemplo correções do SCOUT); a próxima entrega pela esteira as traz.")
    # Do remoto: o aviso novo lá, ou reescrito lá depois de resolvido (o alarme voltou); o SCOUT o lê com git show @{u}:<caminho>.
    def quando_la(nome: str) -> int:  # a hora do último commit do remoto que mexeu nesse alarme
        saida_git = git("log", "-1", "--format=%ct", "@{u}", "--", f".delta-11/alarmes/{nome}").stdout.strip()
        return int(saida_git) if saida_git.isdigit() else 0

    def resolvido_depois(nome: str) -> bool:  # o .resolvido (lá ou aqui) é mais novo que a última vez que o alarme escreveu
        marca_aqui = raiz / ".delta-11" / "alarmes" / f"{nome}.resolvido"
        hora_da_marca = max(quando_la(f"{nome}.resolvido"), int(marca_aqui.stat().st_mtime) if marca_aqui.is_file() else 0)
        return hora_da_marca >= quando_la(nome) and (f"{nome}.resolvido" in remotos or marca_aqui.is_file())
    pendentes = sorted(a for a in (remotos - locais) | mudados_la if not a.endswith(".resolvido") and not resolvido_depois(a))
    novos_pedidos = sorted(a for a in pedidos_la - pedidos_aqui if not a.endswith(".tratado") and f"{a}.tratado" not in pedidos_la | pedidos_aqui)
    for pedido in novos_pedidos:  # o ATLAS não abre arquivo pelo terminal para isso: o conteúdo vem aqui (ao encaminhar, ele escreve `<pedido>.tratado`)
        conteudo = git("show", f"@{{u}}:.delta-11/pedidos-das-leis/{pedido}").stdout.strip().splitlines()[:20]
        saida.append(f"- Pedido que uma lei do produto abriu no repositório remoto, {pedido}: " + " / ".join(conteudo))
    return saida, remotos, pendentes


def vigia_de_fora(raiz: Path, mapa: dict) -> list[str]:
    """O que o vigia de fora da conversa (vigia-de-fora.py) achou, e se ele mesmo parou de dar sinal ou foi desligado (a lei "Sinal de vida").
    Só fala de um vigia que o instalador ligou (a ficha `vivos/vigia/ficha.json`)."""
    pasta = AQUI / "vivos" / "vigia"
    try:
        ficha = json.loads((pasta / "ficha.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    frases = []
    if ficha.get("ficha") and not Path(ficha["ficha"]).is_file():
        frases.append("- O vigia de fora da conversa foi desligado deste computador: com a conversa fechada, uma queda não chega ao dono. "
                      "Avise o dono; quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`.")
    try:
        dado = json.loads((pasta / "sinal.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dado = {}
    intervalo = int(ficha.get("intervalo_minutos") or mapa.get("vigia_de_fora_intervalo_minutos") or 0)
    parado = reg.acordado_desde(float(dado.get("quando") or (pasta / "ficha.json").stat().st_mtime)) / 60
    if intervalo and parado > 3 * intervalo and not frases:
        frases.append(f"- O vigia de fora da conversa parou de dar sinal há {int(parado)} minutos: com a conversa fechada, uma queda não chega ao dono. "
                      f"Avise o dono; o registro dele está em {ficha.get('registro', '?')}.")
    for falha in dado.get("falhas") or []:
        frases.append(f"- O vigia de fora não conseguiu conferir uma parte ({falha}).")
    for queda in dado.get("quedas") or []:
        frases.append(f"- O vigia de fora viu: {queda}")
    if (raiz / ".delta-11" / "painel" / "painel.html").is_file():
        frases.append("- O painel do dono está em `.delta-11/painel/painel.html` (o vigia de fora refaz os dados dele sozinho, com o gasto e o peso).")
    return frases


def o_que_as_camadas_devem(raiz: Path) -> list[str]:
    """As camadas que já passaram e, pelas regras de agora, não existem ou devem o fruto (a conferência por programa). Nunca derruba a
    conversa: se a conferência falha, não diz nada."""
    try:
        especificacao = importlib.util.spec_from_file_location("conferencia_do_aviso", AQUI / "conferencia.py")
        conferencia = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(conferencia)
        devendo = conferencia.camadas_que_devem(raiz)
    except Exception:
        return []
    if not devendo:
        return []
    primeira = devendo[0][0]
    return [f"- ANTES DE QUALQUER OUTRO TRABALHO: pelas regras de agora do Delta-11, faltam coisas em camadas que já passaram (o projeto veio de "
            f"uma versão anterior, ou pulou uma etapa). {conferencia.dizer_o_que_devem(devendo)} Leia a regra de cada falta, nos caminhos acima. "
            f"Conte ao dono em uma linha e reabra a Camada {primeira} (chame o CRONOS para a reabertura); a esteira só aceita entrega "
            f"na Camada {primeira} até ela não dever mais."]


def teste_que_conta_e_nao_roda(raiz: Path, dos_comandos: list[str]) -> list[str]:
    """28/12: a base de site antiga contava `*.spec` como teste e o `vite.config.ts` dela não o rodava. A atualização não troca arquivo
    do produto, então quem já a tem fica avisado até o conserto entrar."""
    if not any(re.match(r"\s*testes\s*:.*\.spec\.", linha) for linha in dos_comandos):
        return []
    config = raiz / "vite.config.ts"
    texto = config.read_text(encoding="utf-8", errors="replace") if config.is_file() else ""
    listas = re.findall(r"\binclude\s*:\s*\[([^\]]*)\]", texto)  # a dos testes é a que cita `.test.` (a do `optimizeDeps` não cita)
    if not any(".test." in lista for lista in listas) or any(".spec." in lista for lista in listas):
        return []
    return ["- Teste que conta e não roda: `testes:` de esteira-comandos.txt conta `*.spec.*` e o `include:` de vite.config.ts não roda nenhum, "
            "então um teste assim passa sem ter rodado. Leve ao CRONOS (sem camada aberta, é um pedido pequeno): o BACK traz o `include:` "
            "e o `exclude:` de `.delta-11/motor/bases/site-ou-app-na-internet/vite.config.ts` e a linha `testes:` do `esteira-comandos.txt` de lá, "
            "mantendo o que este produto acrescentou."]


def main() -> None:
    try:
        pedido = motor.ler(aceita_vazio=True)  # pelo tradutor do programa dito no comando
    except motor.SemPrograma as erro:
        print(f"Situação do produto: o motor do Delta-11 não pode contá-la, e a trava barra tudo: {erro}")
        return
    reg.anotar_sono()
    origem, sessao = pedido["origem"] or "startup", pedido["sessao"]
    raiz = motor.raiz(obrigatoria=False)
    if raiz is None:  # sem `.delta-11` (renomeada ou apagada de fora): a foto da impressão digital ainda acha a pasta do produto
        try:
            import impressao_digital as foto_do_produto
            raiz = foto_do_produto.raiz_pela_foto(pedido["pasta"] or os.getcwd())
        except Exception:
            raiz = None
    raiz = raiz or Path(os.getcwd())
    mapa = json.loads((AQUI / "lugares.json").read_text(encoding="utf-8"))
    silencio = mapa["silencio_max_minutos"]
    # O registro de um CRONOS cuja conversa fechou fica: ele diz quem conduziu cada quadro por último (a trava não deixa
    # acordar um CRONOS de quadro velho). Quem trabalha agora é conferido pela conversa viva.
    quadro = raiz / ".delta-11" / "quadro"
    desta = [r for r in reg.registros() if r.get("sessao") == sessao and r.get("trabalhando") and reg.conversa_roda(r) and reg.ativo(r)]
    if origem in ("clear", "compact"):
        cabeca = "Situação do produto, contada pelo motor do Delta-11 depois de a conversa ser limpa ou resumida:"
    elif origem == "resume":
        cabeca = "Situação do produto, contada pelo motor do Delta-11 ao retomar esta conversa (os CRONOS da conversa anterior não valem mais: para seguir uma camada, ligue um novo):"
    else:
        cabeca = "Situação do produto, contada pelo motor do Delta-11 ao abrir esta conversa (nenhum CRONOS desta conversa está vivo):"
    linhas = [cabeca]
    linhas += o_que_as_camadas_devem(raiz)  # antes de tudo: o time não segue em cima de uma camada que ficou errada (05/12)
    if pedido.get("motor") == "codex":
        # O modelo de cada papel pela lista de hoje da conta (13/12): a lista do Codex muda e um nome gravado na instalação pode ser recusado.
        try:
            import carimbo
            ajustados, aviso = motor.tradutor_de("codex").ajustar_modelos_dos_papeis(raiz, carimbo.casa(), pedido.get("conversa", ""), pedido.get("sessao", ""),
                                                                                    retomada=origem == "resume")
        except Exception as erro:
            ajustados, aviso = [], f"{erro}"
        if aviso:  # 14/12: nunca calado; o ATLAS conta ao dono e não troca o modelo à mão
            linhas.append(f"- Não conferi os modelos dos papéis do Codex contra a lista de hoje da conta: {aviso}")
        if ajustados:
            linhas.append("- Os modelos dos papéis do Codex foram ajustados à lista de hoje da conta (o melhor de cada família): " + "; ".join(ajustados) + ".")
        herdados = []
        for nome in sorted(mapa["agentes"]):
            papel = raiz / ".codex" / "agents" / f"{nome}.toml"
            if not papel.is_file() or papel.is_symlink():
                continue
            try:
                with papel.open(encoding="utf-8") as arquivo:
                    cabecalho = arquivo.read(4096).partition("developer_instructions =")[0]
            except (OSError, UnicodeError):
                continue
            if ("# família ausente no catálogo da instalação" in cabecalho.splitlines()
                    and not re.search(r"^\s*model\s*=", cabecalho, flags=re.MULTILINE)):
                herdados.append(nome)
        if herdados:
            linhas.append("- A lista de modelos do Codex desta conta não tem a família destes papéis: "
                          + ", ".join(herdados) + ". Eles usam o modelo da conversa.")
    for vivo in desta:
        linhas.append(f"- O CRONOS de {vivo.get('quadro')} trabalha nesta conversa: agentId {vivo.get('agente')} (fale com ele por mensagem).")
    if origem in ("clear", "compact"):  # a mesma conversa: o CRONOS que terminou nela ainda acorda por mensagem
        for caido in reg.caidos_a_retomar(raiz, sessao):
            linhas.append(f"- O CRONOS de {caido.get('quadro')} {reg.como_parou(caido)} nesta conversa: agentId {caido.get('agente')} (para seguir de onde "
                          "parou, mande mensagem a ele, ou ligue outro no lugar).")
        for parado in (r for r in reg.registros() if r.get("sessao") == sessao and r.get("agente") and not r.get("trabalhando") and not reg.velho(r)):
            linhas.append(f"- O CRONOS de {parado.get('quadro')} terminou nesta conversa: agentId {parado.get('agente')} (para seguir, mande mensagem a ele).")
    abertos = 0
    for pasta in sorted(p for p in quadro.iterdir() if p.is_dir()) if quadro.is_dir() else []:
        if not ((pasta / "abertura.md").is_file() or (pasta / "quadro.md").is_file()):
            continue  # só linhas (Destruidor da Luz, SCOUT): não é camada nem pedido
        situacao = situacao_de(pasta)
        if situacao.startswith(FECHADAS) or re.match(r"parada\b", situacao):
            continue
        abertos += 1
        arquivos = [a for a in pasta.rglob("*") if a.is_file()]
        minutos = int((time.time() - max(a.stat().st_mtime for a in arquivos)) / 60) if arquivos else None
        quem = reg.trabalhando_em(pasta.name.lower())
        if any(v.get("sessao") == sessao for v in quem) or any(pasta.name.lower() in (v.get("quadro"), *v.get("quadros", [])) for v in desta):
            cronos = "o CRONOS desta conversa trabalha nele"
        elif quem:
            cronos = "um CRONOS trabalha nele agora, em outra conversa aberta"
        else:
            cronos = "nenhum CRONOS trabalhando"
        quando = "quadro vazio" if minutos is None else f"o quadro mudou há {minutos} minutos"
        linhas.append(f"- {pasta.name}: {situacao}; {quando}; {cronos}.")
        abertura = (pasta / "abertura.md").read_text(encoding="utf-8") if (pasta / "abertura.md").is_file() else ""
        chamada = re.search(r"^chamada ao dono\W*:\s*(.+)$", abertura, re.IGNORECASE | re.MULTILINE)
        if chamada and situacao.startswith("esperando o dono"):
            linhas.append(f"  Chamada ao dono registrada na abertura: {chamada.group(1).strip()}")
    if not abertos:
        linhas.append("- Nenhuma camada ou pedido aberto no quadro.")
    for frase in reg.parados_no_meio(raiz):  # a conversa fechou com agentes trabalhando: "esperando o dono" não esconde isso
        linhas.append(f"- Trabalho parado no meio em {frase}: ligue um CRONOS do quadro, que segue por ele.")
    linhas += vigia_de_fora(raiz, mapa)  # a lei "Sinal de vida": o vigia de fora que parou de dar sinal é dito aqui
    atualizado = raiz / ".delta-11" / "motor" / "atualizado-com-camada-aberta.md"
    tratada = any(a.stat().st_mtime > atualizado.stat().st_mtime and "motor atualizado: tratado" in a.read_text(encoding="utf-8", errors="replace").lower()
                  for a in quadro.glob("*/abertura.md")) if atualizado.is_file() and quadro.is_dir() else False
    if atualizado.is_file() and not tratada:
        resumo = " / ".join(l.strip("- ").strip() for l in atualizado.read_text(encoding="utf-8").splitlines()[1:8] if l.strip())
        linhas.append("- O motor foi atualizado com trabalho pela metade. A lista descreve o instante da atualização. Para retomar, leve ao CRONOS a lista e os recibos posteriores. Ele confere o que ainda falta, consulta o ARQUITETO se o produto for grande "
                      f"e registra a retomada na camada atual ou, se o caminho mudou, na reabertura: {resumo}")
    if (raiz / ".delta-11" / "ponto-de-partida.md").is_file() and not (raiz / ".delta-11" / "luz.md").is_file():
        linhas.append("Este produto veio do Delta-11 antigo. Antes de começar a Luz, leia `.delta-11/ponto-de-partida.md` e comece a conversa da Luz "
                      "pelo meio: mostre ao dono, em poucas linhas, o que o produto é e onde parou, e peça que ele confirme ou corrija.")
    publicacao = raiz / ".delta-11" / "esteira" / "publicacao.md"  # a publicação que esperou o GitHub (opção C): o que deu errado chega ao time
    if publicacao.is_file():
        primeira = publicacao.read_text(encoding="utf-8", errors="replace").strip().splitlines()[:1]
        if primeira and primeira[0].startswith("ALERTA") and "Volta ao time" in primeira[0]:  # reprovou antes da última rodada: é do time (08/12)
            linhas.append("- A última publicação não foi ao ar: " + primeira[0].removeprefix("ALERTA: ") + " Leve ao CRONOS da camada aberta (sem "
                          "camada aberta, abra um pedido de conserto); não chame o dono por isso.")
        elif primeira and primeira[0].startswith("ALERTA"):
            linhas.append("- A última publicação não foi ao ar: " + primeira[0].removeprefix("ALERTA: ") + " Conte ao dono em uma linha e leve ao CRONOS.")
    if (raiz / ".delta-11" / "esteira" / "repositorio-publico.md").is_file():  # o dono escolhe, sabendo o que fica visível
        linhas.append("- O repositório do produto no GitHub está público: as anotações dos agentes (.delta-11/) ficam visíveis a qualquer pessoa. "
                      "Conte ao dono em uma linha e pergunte se ele quer voltar a privado (`gh repo edit --visibility private`); a escolha é dele.")
    esperando = raiz / ".delta-11" / "esteira" / "publicar"
    if esperando.is_dir() and any(esperando.glob("*.json")):
        linhas.append(f"- {len(list(esperando.glob('*.json')))} publicação(ões) esperando o teste do GitHub aprovar; sai sozinha.")
    comandos = raiz / "esteira-comandos.txt"
    dos_comandos = comandos.read_text(encoding="utf-8", errors="replace").splitlines() if comandos.is_file() else []
    if not all(any(re.match(rf"\s*{chave}\s*:\s*\S", l) for l in dos_comandos) for chave in ("testar", "testes")):
        linhas.append("- esteira-comandos.txt ainda não tem as linhas `testar:` e `testes:`: a esteira recusa tudo até os comandos serem escritos "
                      "(quem os escreve: o BACK).")
    elif dos_comandos and not any(re.match(r"\s*sistemas\s*:\s*\S", l) for l in dos_comandos):
        linhas.append("- Falta dizer para quais sistemas é o produto (a linha `sistemas:` de esteira-comandos.txt): sem ela, a esteira recusa tudo. "
                      "Pelo tipo (site, loja ou serviço na internet: linux; app de Mac: mac) decida você; num programa de computador, ou na dúvida, "
                      "pergunte ao dono (Mac, Windows, Linux, um ou mais). O BACK põe a linha.")
    linhas += teste_que_conta_e_nao_roda(raiz, dos_comandos)
    if not all(any(re.match(rf"\s*{chave}\s*:\s*\S", l) for l in dos_comandos) for chave in ("testar", "testes")):
        if (raiz / ".delta-11" / "motor" / "esteira-propria-trocada.md").is_file():
            linhas.append("- A esteira que o produto tinha construído foi trocada pela do motor: os testes e pulsos antigos dela continuam no código "
                          "(um pedido os tira, ou o `testar:` os chama).")
    de_la, remotos, do_remoto = de_fora(raiz)
    linhas += de_la
    alarmes = raiz / ".delta-11" / "alarmes"
    todos = ({a.name for a in alarmes.iterdir() if a.is_file()} if alarmes.is_dir() else set())
    def resolvido(aviso: str) -> bool:  # o SCOUT marca o resolvido; o alarme que volta reescreve o aviso depois dele
        marca = alarmes / f"{aviso}.resolvido"
        if marca.is_file():
            return (alarmes / aviso).stat().st_mtime <= marca.stat().st_mtime
        return f"{aviso}.resolvido" in remotos
    avisos = sorted(a for a in todos if not a.endswith(".resolvido") and not resolvido(a))
    pedidos_das_leis = raiz / ".delta-11" / "pedidos-das-leis"
    nomes_pedidos = {a.name for a in pedidos_das_leis.iterdir() if a.is_file()} if pedidos_das_leis.is_dir() else set()
    abertos_pelas_leis = sorted(a for a in nomes_pedidos if not a.endswith(".tratado") and f"{a}.tratado" not in nomes_pedidos)
    if abertos_pelas_leis:
        linhas.append("- Pedidos que uma lei do produto abriu (trate como pedido do dono; depois escreva `<pedido>.tratado`): " + ", ".join(abertos_pelas_leis) + ".")
    todos_os_avisos = avisos + [f"{a} (no repositório remoto)" for a in do_remoto if a not in avisos]
    linhas.append(f"- Avisos do alarme do produto: {', '.join(todos_os_avisos)}." if todos_os_avisos else "- Nenhum aviso do alarme, aqui nem no repositório remoto.")
    try:  # a impressão digital do produto (só com a porta do Codex): o que a trava não alcança, o motor confere
        import impressao_digital as digital
        if digital.ativa(raiz):
            for nota in digital.aprovar_pelo_time(raiz):
                linhas.insert(1, f"- Impressão digital: {nota}.")
            mudou = digital.comparar(raiz)
            if mudou:
                linhas.insert(1, "- " + digital.frase_do_aviso(mudou))
    except Exception as erro:
        linhas.insert(1, f"- Não deu para conferir a impressão digital do produto ({type(erro).__name__}: {erro}): avise o dono antes de seguir.")
    # A atualização do Delta-11 que não terminou neste projeto (23/12): o atualizador deixa a marca com o motivo; ela sai quando uma atualização passa.
    try:
        nao_terminou = [l.strip() for l in (raiz / ".delta-11" / "esteira" / "atualizacao-nao-terminou.md").read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
    except OSError:
        nao_terminou = []
    if len(nao_terminou) >= 2:
        linhas.append(f"- A última atualização do Delta-11 não terminou neste projeto (em {nao_terminou[0][:16].replace('T', ' às ')}). Motivo: {nao_terminou[1]} "
                      "O projeto segue na versão de antes e funciona. ATLAS: conte isto ao dono com estas palavras, sem resumir; resolvido o motivo, "
                      "peça o \"pode\" dele e rode `python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py atualizar --pode` (o dono não digita nada)."
                      + (" " + " ".join(nao_terminou[2:]) if nao_terminou[2:] else ""))
    # O armazém das bibliotecas é um só, na fábrica (23/12): uma pasta `.pnpm-store/` dentro do produto é sinal de comando que rodou sem a esteira nem a caixa.
    if (raiz / ".pnpm-store").is_dir():
        linhas.append("- Há um armazém de bibliotecas dentro deste produto (a pasta `.pnpm-store/`): algum comando chamou o pnpm sem passar pela esteira "
                      "nem pela caixa do produto, e as bibliotecas ficaram guardadas aqui em vez de no armazém único do Delta-11 "
                      "(`~/.delta-11/armazem-de-bibliotecas`). ATLAS: mande o BACK achar o comando, passá-lo pela caixa do produto e apagar essa pasta; ela não vai ao git.")
    # Cópias pela esteira (Codex): as cópias órfãs que a esteira criou saem (a esteira, com o programa dela, diz o que tirou e o que ficou esperando decisão)
    sinais_de_copias = raiz / ".delta-11" / "esteira" / "copias"
    copias = raiz / ".claude" / "worktrees"  # as cópias de candidata do Claude Code também: abandonadas, o trabalho vai para o ramo e a pasta sai
    # O trabalho de uma cópia que saiu fica num ramo guardado (23/12): enquanto houver um, a esteira lembra dele (ou o tira, se já entrou inteiro)
    try:
        ha_ramo_guardado = bool(subprocess.run(["git", "for-each-ref", "--count=1", "--format=%(refname)", "refs/heads/guardado", "refs/heads/copia-guardada",
                                                "refs/heads/worktree-*"], cwd=raiz, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                               timeout=5).stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        ha_ramo_guardado = False
    if ((sinais_de_copias.is_dir() and any(sinais_de_copias.glob("*.json"))) or (copias.is_dir() and any(copias.iterdir())) or ha_ramo_guardado) \
            and (AQUI / "esteira.py").is_file():
        # A limpeza que não roda, ou que para no meio, vira uma linha (23/12): calada, as cópias ficavam para sempre e ninguém sabia por quê
        try:
            varreu = subprocess.run([sys.executable, "-I", "-B", str(AQUI / "esteira.py"), "--varrer-copias"], cwd=raiz, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            ditas = [l for l in varreu.stdout.splitlines() if l.startswith("- ")]
            if varreu.returncode != 0 and not any("limpeza das cópias" in l for l in ditas):
                motivo = [l.strip() for l in (varreu.stderr or varreu.stdout or "").splitlines() if l.strip()]
                ditas.append("- A limpeza das cópias de candidata não terminou (%s). Ela tenta de novo na próxima abertura de conversa; se repetir, "
                             "ATLAS, conte ao dono: é defeito do Delta-11, não do produto." % (motivo[-1][:200] if motivo else "a esteira não disse o motivo"))
            linhas += ditas
        except subprocess.TimeoutExpired:
            linhas.append("- A limpeza das cópias de candidata passou de 60 segundos e foi interrompida: nada foi perdido, e ela continua na próxima abertura "
                          "de conversa. Se repetir, ATLAS, conte ao dono: é defeito do Delta-11, não do produto.")
        except (OSError, subprocess.SubprocessError, ValueError) as erro:
            linhas.append("- A limpeza das cópias de candidata não rodou (%s: %s). Ela tenta de novo na próxima abertura de conversa; se repetir, "
                          "ATLAS, conte ao dono: é defeito do Delta-11, não do produto." % (type(erro).__name__, " ".join(str(erro).split())[:200]))
    # O trabalho parado na mesa (issue #22, 22/12): arquivos do produto mudados na pasta principal sem entrar pela esteira, com nenhum CRONOS trabalhando
    # (com um trabalhando, é o trabalho dele em curso). A esteira, com o programa dela, conta; o CRONOS os vê com `sh esteira cronos --na-mesa`.
    if (AQUI / "esteira.py").is_file() and not any(r.get("trabalhando") and reg.conversa_roda(r) and reg.ativo(r) for r in reg.registros()):
        try:
            contou = subprocess.run([sys.executable, "-I", "-B", str(AQUI / "esteira.py"), "--contar-na-mesa"], cwd=raiz, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            linhas += [l for l in contou.stdout.splitlines() if l.startswith("- ")]
        except (OSError, subprocess.SubprocessError, ValueError):  # o aviso nunca cai por isto (no Windows, uma esteira antiga escreve na página de código dele)
            pass
    # A versão nova do Delta-11 (plano de 21/12): ao abrir a conversa, a porta `versao --aviso` pergunta ao GitHub no máximo uma vez por dia neste
    # computador, com espera curta, e só escreve quando há versão nova; sem internet cala. A mesma conversa que continua não pergunta de novo.
    if origem not in ("clear", "compact") and (AQUI / "portas-do-atlas.py").is_file():
        try:
            versao = subprocess.run([sys.executable, "-I", "-B", str(AQUI / "portas-do-atlas.py"), "versao", "--aviso"], cwd=raiz, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=25, stdin=subprocess.DEVNULL)
            linhas += [l for l in versao.stdout.splitlines() if l.startswith("- ")]
        except (OSError, subprocess.SubprocessError, ValueError):  # o aviso nunca cai por isto
            pass
    linhas.append(f"Hora agora: {time.strftime('%Y-%m-%d %H:%M %z')}. (silencio_max = {silencio} minutos)")
    print("\n".join(linhas))
    try:  # o painel do dono abre no navegador ao começar a conversa, no máximo uma vez a cada 8 horas (painel.py); nunca falha a conversa
        import painel
        painel.abrir_na_conversa(raiz, motor.gaveta_do_sistema())
    except Exception:
        pass


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception as erro:
        print(f"Situação do produto: o motor não conseguiu ler o quadro ({type(erro).__name__}: {erro}).")
    sys.exit(0)
