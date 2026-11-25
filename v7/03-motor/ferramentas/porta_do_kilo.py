"""A porta do Kilo Code no montador do Delta-11 v7 (Etapa 4 do plano): o que se GERA a partir das fontes de sempre, para o Kilo abrir um produto como o ATLAS.

Não tem fonte própria: lê `agentes.md`, `rotas.md`, `lugares.md` e as páginas, pelo montador (`montar-agentes.py`, que o chama). Gera, em `porta-de-entrada/kilo/`:
  agents/<papel>.md   a página de cada agente no formato do Kilo (`.kilo/agents/`): `mode` (o ATLAS é o agente principal; os outros só se chamam pelo `task`) e `permission`
                      com o catch-all `"*": deny` primeiro (derruba toda ferramenta nativa e toda ferramenta de outro servidor) e depois só as ferramentas do servidor do papel
                      (`delta11-<papel>_<ferramenta>`) e, para quem chama, o `task` só para os papéis que as rotas de `rotas.md` dão.
  kilo.jsonc          a configuração do projeto: o ATLAS como agente principal, a profundidade das chamadas, a conversa sem compartilhar, os agentes principais que o Kilo traz sem
                      nenhuma ferramenta (`"*": deny`), e um servidor do Delta-11 por papel (`delta11-<papel>`, `--papel <papel>`).
Os três arquivos escritos à mão moram ao lado: `delta11-trava.js` (o plugin), `delta11-kilo` e `delta11-kilo.cmd` (os atalhos).

Três peças seguram o Kilo, e nenhuma depende do plugin (que, no Kilo, deixa passar quando não carrega): as ferramentas nativas desligadas pelo `"*": deny` de cada agente, a
lista de ferramentas de cada papel e o servidor de cada papel, que falha fechado. O plugin é a segunda linha.

Por que `--papel` por servidor e não o carimbo do Codex (decisão, com o motivo): o carimbo precisa de um gancho que REESCREVA a entrada da ferramenta (o `updatedInput` do Codex). O
`tool.execute.before` do Kilo pode mexer nos argumentos (`output.args`), mas o plugin é o único que carimbaria, e o Kilo o deixa passar sem aviso quando ele não carrega: sem plugin,
nada carimbaria e o servidor recusaria tudo, ou (pior) um servidor sem papel fixo aceitaria um carimbo falso. Com `--papel` fixo na linha de comando de cada servidor, o papel não
depende de nenhum gancho nem do que o modelo diz: é o mesmo desenho do Kimi Code, e o Kilo já separa as ferramentas por servidor (`<servidor>_<ferramenta>`).
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

PASTA_DAS_PAGINAS = "agents"
ATLAS = "atlas"
PROFUNDIDADE_DAS_CHAMADAS = 4  # o ATLAS (0) chama o CRONOS (1), que chama o Selador (2), que chama o leitor do teste (3): o Kilo barra a chamada de quem já tem esse tanto de agentes acima; 4 deixa folga de um
AGENDAMENTOS_DO_KILO = {"CronCreate": "cron_create", "CronList": "cron_list", "CronDelete": "cron_delete"}  # o Kilo tem os três como ferramentas nativas (o ATLAS agenda o vigia de silêncio)
AGENTES_DO_KILO_SEM_FERRAMENTA = ["code", "plan", "debug", "orchestrator", "ask"]  # os agentes principais que o Kilo traz: quem trocasse para um deles teria as ferramentas nativas
TEMPO_DAS_FERRAMENTAS_MS = 660_000  # o servidor deixa um comando rodar até 600 s (a esteira); o Kilo espera um pouco mais (sem isso, ele desiste aos 60 s)
INICIO_DO_ARQUIVO = "// delta-11 (arquivo do instalador: ele o reescreve a cada atualização; o que for escrito aqui dentro se perde)"
MARCA_DA_PAGINA = "## Neste programa (Kilo Code)"  # a seção que só as páginas geradas pelo motor têm: o que o instalador e a troca de IA reconhecem como dele
NIVEL_DO_MODELO = {"opus": "modelo_forte", "sonnet": "modelo_medio", "haiku": "modelo_leve"}  # a coluna `modelo` de agentes.md → o nome do nível em perfis-de-ia.json


def _kimi():
    """A porta do Kimi (porta_do_kimi.py): as ferramentas que cada papel tem no servidor e as rotas são as mesmas; um fato, um lugar."""
    especificacao = importlib.util.spec_from_file_location("porta_do_kimi_do_kilo", Path(__file__).resolve().parent / "porta_do_kimi.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def ferramentas_do_papel(agente: dict, usam_a_tela: list[str]) -> list[str]:
    """Os nomes das ferramentas do servidor do papel, como o Kilo os chama: `delta11-<papel>_<ferramenta>`."""
    return [f"delta11-{agente['nome']}_{f}" for f in _kimi().ferramentas_do_servidor(agente, usam_a_tela)]


def permissoes(agente: dict, rotas: list[dict], usam_a_tela: list[str]) -> list[str]:
    """As linhas da chave `permission` da página. O catch-all vem primeiro (a última regra que casa vence). Nunca há `deny` explícito de servidor de outro papel: o Kilo copia
    para o agente chamado os `deny` de ferramenta de servidor de quem o chama, e o chamado perderia as dele."""
    linhas = ["permission:", '  "*": deny']
    linhas += [f"  {f}: allow" for f in ferramentas_do_papel(agente, usam_a_tela)]
    chamados = _kimi().papeis_chamados(agente["nome"], rotas)
    if chamados:
        linhas += ["  task:", '    "*": deny', *[f"    {c}: allow" for c in chamados]]
    tem = _kimi().nomes_das_ferramentas(agente)
    linhas += [f"  {AGENDAMENTOS_DO_KILO[a]}: allow" for a in _kimi().AGENDAMENTOS if a in tem]
    return linhas


def trecho_do_kilo(extra: str, agente: dict, ferramentas: list[str], chama_agentes: bool) -> str:
    """O trecho "o motor do Delta-11" da página, no jeito do Kilo: o mesmo texto do Claude Code, com o que é só dele trocado (a busca pelo terminal, o SendMessage) e o que o
    Kilo tem de diferente dito numa seção curta. A linha `Quem te chama` fica só com os nomes (o motivo de cada chamada está na linha de quem chama)."""
    papel = agente["nome"]
    saida: list[str] = []
    for linha in extra.split("\n"):
        if linha.startswith("No Mac, quem tem terminal não tem as ferramentas Grep e Glob"):
            continue  # no Kilo, quem tem terminal tem `buscar` e `listar`, e a trava confere cada arquivo achado
        linha = linha.replace("; no Mac, busque com `grep -rn`", "")  # a linha curta do terminal do ATLAS e do CRONOS: aqui eles têm `buscar`
        if linha.startswith("- **Mensagem ao ATLAS**"):
            linha = re.sub(r" Como: .*$", " Como: o Kilo não tem SendMessage: encerre a resposta com a marca; o ATLAS a lê.", linha)
        elif linha.startswith("- **Mensagem ao "):
            linha = re.sub(r" Como: .*$", " Como: `task` com `task_id` e `subagent_type`, começando pelo que mudou (sem SendMessage).", linha)
        elif linha.startswith("- **Quem te chama ou te manda recado:**"):
            quem = re.findall(r"(?:^|; )([A-ZÀ-Ú][A-ZÀ-Ú-]+) \(", linha.split(":** ", 1)[1])
            linha = "- **Quem te chama ou te manda recado:** " + ", ".join(quem) + "."
        saida.append(linha)
    texto = "\n".join(saida)
    nomes = [f.split("_", 1)[1] for f in ferramentas]
    secao = ["## Neste programa (Kilo Code)",
             f"Suas ferramentas são `delta11-{papel}_<ferramenta>`: {', '.join(f'`{n}`' for n in nomes)}."]
    if "esteira" in nomes or "caixa_do_produto" in nomes:
        secao.append("`esteira` e `caixa_do_produto` recebem os argumentos em lista; `tempo_limite` (segundos, até 600) faz o papel de `timeout`.")
    if "TaskStop" in _kimi().nomes_das_ferramentas(agente):
        secao.append("O Kilo não tem `TaskStop`: não pare o CRONOS que caiu; ligue o substituto.")
    if chama_agentes:
        secao.append("O `Agent` das regras é a ferramenta `task`: `subagent_type` é o papel e `background: true` é `run_in_background: true`.")
    secao.append("O relógio não chega sozinho: chame `relogio` ao começar e a cada etapa.")
    return "\n".join(secao) + "\n\n" + texto


def pagina_do_kilo(m, agente: dict, lugares: list[dict], rotas: list[dict]) -> tuple[str, int]:
    """(texto da página do Kilo, palavras que o motor acrescenta). A frente é a do Kilo; o corpo e o trecho do motor são os da página do Claude Code."""
    kimi = _kimi()
    texto, _, _ = m.montar(agente, lugares, rotas)
    corpo_e_extra = texto.split("\n---\n\n", 1)[1]  # depois do cabeçalho (frontmatter) do Claude
    corpo, extra = corpo_e_extra.rsplit("\n\n---\n\n", 1)
    ferramentas = ferramentas_do_papel(agente, m.USAM_A_TELA)
    chama = bool(kimi.papeis_chamados(agente["nome"], rotas))
    extra_kilo = trecho_do_kilo(extra.rstrip("\n"), agente, ferramentas, chama)
    for perigo in ("{env:", "{file:"):  # o Kilo troca estes pelo valor de uma variável ou de um arquivo ao ler a página: uma página que os tenha seria lida errado (ou recusada)
        if perigo in corpo or perigo in extra_kilo:
            raise ValueError(f"a página de {agente['nome']} tem `{perigo}`, que o Kilo trocaria ao ler a página")
    frente = ["---", f"description: {json.dumps(agente['quando usar'], ensure_ascii=False)}", f"mode: {'primary' if agente['nome'] == ATLAS else 'subagent'}",
              *permissoes(agente, rotas, m.USAM_A_TELA), "---"]
    cabecalho = len(m.CABECALHO_CORPO.format(papel=agente["papel"], palavras=m.valores()["palavras_por_pagina"][0]).split()) if (m.PAGINAS / f"{agente['papel'].upper()}.md").is_file() else 0
    return "\n".join(frente) + "\n\n" + corpo + "\n\n---\n\n" + extra_kilo + "\n", len(extra_kilo.split()) + cabecalho


def kilo_jsonc(agentes: list[dict]) -> str:
    """`.kilo/kilo.jsonc`: um servidor por papel, com os argumentos fixos (o papel vem da linha de comando, nunca do agente). O comando `python3` é o do Mac e do Linux: o instalador o
    troca pelo do sistema (sistemas/). O Kilo roda o servidor na pasta em que foi aberto (a do produto), onde o caminho de `args` vale."""
    servidores = {}
    for a in agentes:
        servidores[f"delta11-{a['nome']}"] = {
            "type": "local",
            "command": ["python3", "-I", "-B", ".claude/hooks/delta-11/servidor-mcp.py", "--papel", a["nome"]],
            "enabled": True,
            "timeout": TEMPO_DAS_FERRAMENTAS_MS,
        }
    sem_ferramenta = {nome: {"permission": {"*": "deny"}} for nome in AGENTES_DO_KILO_SEM_FERRAMENTA}
    return INICIO_DO_ARQUIVO + "\n" + json.dumps({"$schema": "https://app.kilo.ai/config.json", "default_agent": ATLAS, "subagent_depth": PROFUNDIDADE_DAS_CHAMADAS, "share": "disabled", "agent": sem_ferramenta, "mcp": servidores},
                                                 ensure_ascii=False, indent=2) + "\n"


def modelo_no_kilo(perfis: dict, perfil: str, nivel_do_claude: str) -> str:
    """O `fornecedor/modelo` do Kilo para um papel do nível `nivel_do_claude` (opus, sonnet ou haiku) no perfil de IA. Vazio quando o perfil não diz o fornecedor no Kilo
    (o `claude` e o `gateway`: o Kilo fica com o modelo que o dono escolheu nele) ou o nível não existe."""
    dados = perfis.get(perfil) or {}
    fornecedor, nome = dados.get("fornecedor_no_kilo", ""), dados.get(NIVEL_DO_MODELO.get(nivel_do_claude, ""), "")
    return f"{fornecedor}/{nome}" if fornecedor and nome else ""


def com_o_modelo(pagina: str, modelo: str) -> str:
    """A página com `model: <modelo>` logo depois de `mode:` (e sem o `model:` que já tivesse); sem modelo, a página sem `model:`."""
    cabecalho, separador, corpo = pagina.partition("\n---\n")
    linhas = [l for l in cabecalho.split("\n") if not l.startswith("model:")]
    if modelo:
        onde = next(i for i, l in enumerate(linhas) if l.startswith("mode:"))
        linhas.insert(onde + 1, f"model: {modelo}")
    return "\n".join(linhas) + separador + corpo


def nivel_do_papel(agentes: Path, papel: str) -> str:
    """O `model:` da página do papel no Claude Code (opus, sonnet ou haiku); é o nível que a coluna `modelo` de agentes.md deu."""
    for linha in (agentes / f"{papel}.md").read_text(encoding="utf-8").split("\n---\n", 1)[0].split("\n"):
        if linha.startswith("model:"):
            return linha.split(":", 1)[1].strip()
    return ""


def aplicar_a_ia(paginas: Path, agentes: Path, perfil: str, perfis: dict) -> list[str]:
    """Põe o modelo da IA `perfil` em cada página do Kilo de `paginas` (o `.kilo/agents/` do produto), pelo nível do papel (`agentes/<papel>.md`). Sem fornecedor no Kilo para o
    perfil, tira o `model:` das páginas. Só toca nas páginas do motor (com a seção do Kilo e o papel em `agentes/`). Devolve os papéis que ficaram com modelo."""
    com_modelo = []
    for pagina in sorted(paginas.glob("*.md")):
        if MARCA_DA_PAGINA not in pagina.read_text(encoding="utf-8", errors="replace") or not (agentes / f"{pagina.stem}.md").is_file():
            continue  # um agente do dono (o instalador o deixa na pasta): não é do motor, e nem o `model:` dele se toca
        modelo = modelo_no_kilo(perfis, perfil, nivel_do_papel(agentes, pagina.stem))
        novo = com_o_modelo(pagina.read_text(encoding="utf-8"), modelo)  # lido ANTES de abrir para gravar, que esvazia o arquivo
        with open(pagina, "w", encoding="utf-8", newline="\n") as arquivo:  # o write_text(newline=) só existe a partir do Python 3.10; o python3 do Mac é o 3.9
            arquivo.write(novo)
        if modelo:
            com_modelo.append(pagina.stem)
    return com_modelo


def gerar(m, agentes: list[dict], lugares: list[dict], rotas: list[dict]) -> tuple[dict[str, str], dict[str, int]]:
    """({caminho relativo a porta-de-entrada/kilo/: texto}, {papel: palavras que o motor acrescenta na página do Kilo})."""
    arquivos: dict[str, str] = {}
    palavras: dict[str, int] = {}
    for a in agentes:
        arquivos[f"{PASTA_DAS_PAGINAS}/{a['nome']}.md"], palavras[a["nome"]] = pagina_do_kilo(m, a, lugares, rotas)
    arquivos["kilo.jsonc"] = kilo_jsonc(agentes)
    return arquivos, palavras
