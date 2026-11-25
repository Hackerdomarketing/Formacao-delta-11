#!/usr/bin/env python3
"""Pulso dos perfis de IA (agentes/perfis-de-ia.json, ferramentas/perfil_de_ia.py, instalar.py --ia e trocar-ia.py).

Prova, em pastas descartáveis e com um arquivo de chaves de mentira (nunca o do dono, nunca uma chamada paga a uma IA):
(a) cada perfil tem endereço https, três modelos, a entrada do cofre, a fonte (URL oficial) e a data da leitura, ou `conferido: false` com o motivo;
(b) aplicar um perfil escreve as variáveis certas e o `apiKeyHelper` (só o COMANDO que lê do cofre), e o arquivo não tem nada com cara de chave;
(c) voltar para `claude` deixa a configuração local como estava antes de qualquer perfil;
(d) a atualização mantém a IA da pasta (e `--atualizar --ia claude` volta ao Claude);
(e) a configuração local fica fora do git;
(f) o `gateway` sem endereço e um perfil desconhecido recusam com frase clara, sem mexer em nada;
(g) chave ausente do cofre: o `trocar-ia.py` recusa com a frase combinada;
(h) as proteções do instalador continuam (ele ainda tira o modo fork e mantém as instruções pessoais de fora).
(i) os dois jeitos de cada IA, com nomes que dizem quem paga (minimax-assinatura e minimax-api, kimi-assinatura e kimi-api), e os nomes antigos como apelidos;
(j) o aluno: a chave mora no arquivo de chaves do Delta-11 (~/.delta-11/chaves-das-ias.env), o --guardar grava lá (permissão 600), e sem a linha
    no arquivo a chave é dada como ausente, com a frase que ensina onde pô-la.
Uso: python3 testar-perfis-de-ia.py   (sai com 1 se algo não sair como deve)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import atexit
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `\ufffd` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

MOTOR = Path(__file__).resolve().parent.parent
FERRAMENTAS = MOTOR / "ferramentas"
PERFIS = MOTOR / "agentes" / "perfis-de-ia.json"
INSTALAR = FERRAMENTAS / "instalar.py"
TROCAR = FERRAMENTAS / "trocar-ia.py"
AJUDANTE = FERRAMENTAS / "chave-do-cofre.py"
MODULO = FERRAMENTAS / "perfil_de_ia.py"
VALOR_FALSO = "valor-falso-de-"  # o que o arquivo de chaves de mentira guarda: nunca pode aparecer em arquivo
# Sem as variáveis GIT_* de um commit em andamento: dentro do gancho, elas apontariam o git do teste para o repositório real.
AMBIENTE = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
# A chave do carimbo de cada produto instalado vai para uma casa de mentira (a marca `.pulso-de-mentira` a faz valer): a casa de verdade não é tocada.
CASA_DE_MENTIRA = tempfile.mkdtemp(prefix="casa-do-pulso-")
Path(CASA_DE_MENTIRA, ".pulso-de-mentira").write_text("", encoding="utf-8")
atexit.register(shutil.rmtree, CASA_DE_MENTIRA, ignore_errors=True)
AMBIENTE["DELTA11_PULSO_CASA"] = CASA_DE_MENTIRA
VARIAVEIS_DA_IA = ("ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL",
                   "ANTHROPIC_DEFAULT_HAIKU_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL")
FRASE_DA_CHAVE_AUSENTE = "não achei a chave do DeepSeek (entrada API_DEEPSEEK); guarde-a no arquivo de chaves do Delta-11"


def carregar_modulo():
    especificacao = importlib.util.spec_from_file_location("perfil_de_ia_do_pulso", MODULO)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def escrever_chaves_de_mentira(nomes: list[str]) -> Path:
    """O arquivo de chaves do Delta-11 na casa de mentira, com um valor falso por nome. A casa de verdade nunca é tocada."""
    arquivo = Path(CASA_DE_MENTIRA) / ".delta-11" / "chaves-das-ias.env"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text("".join(f"{nome}={VALOR_FALSO}{nome}\n" for nome in nomes), encoding="utf-8")
    return arquivo


def rodar(*argumentos: str, ambiente: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", *argumentos], capture_output=True, text=True, env=ambiente, encoding="utf-8")


def ler(arquivo: Path) -> dict:
    return json.loads(arquivo.read_text(encoding="utf-8"))


def o_que_parece_chave(texto: str) -> str:
    """O trecho que parece uma chave (vazio se nada parece): `sk-` seguido de letras e números, ou qualquer sequência de mais de 30 letras e números seguidos fora de endereço e caminho."""
    texto = re.sub(r'"PATH"\s*:\s*"(?:[^"\\]|\\.)*"', '"PATH": ""', texto)  # o caminho de busca é uma lista de pastas, nunca uma chave (no Windows tem nomes longos, como `ServiceFabricLocalClusterManager`)
    sem_enderecos = re.sub(r"https?://\S+|[/~][^\s\"]*", " ", texto)
    achou = re.search(r"sk-[A-Za-z0-9]{16,}", texto) or re.search(r"[A-Za-z0-9]{31,}", sem_enderecos)
    return achou.group(0) if achou else ""


def tem_cara_de_chave(texto: str) -> bool:
    return bool(o_que_parece_chave(texto))


def main() -> int:
    falhas: list[str] = []

    def conferir(nome: str, certo: bool) -> None:
        print(f"  {'ok' if certo else 'ERRADO'} — {nome}")
        if not certo:
            falhas.append(nome)

    def tentar(nome: str, prova) -> None:
        """Roda a prova; qualquer erro (arquivo que ainda não existe, frase diferente) é um caso que falhou, não um pulso que quebrou."""
        try:
            antes = len(falhas)
            conferir(nome, bool(prova()))
            if len(falhas) > antes and desta_vez.get("detalhe"):  # o que o instalador disse e o que ficou na configuração (só quando o caso falha)
                print(f"      detalhe: {str(desta_vez['detalhe'])[:900]}")
        except Exception as erro:  # noqa: BLE001 — o motivo vai na linha do caso
            print(f"  ERRADO — {nome}  [{type(erro).__name__}: {str(erro)[:120]}]")
            falhas.append(nome)

    perfis: dict = {}
    try:
        perfis = json.loads(PERFIS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    apelidos = perfis.pop("_apelidos", {}) if isinstance(perfis, dict) else {}
    atuais = list(perfis)  # os nomes de agora; os antigos entram abaixo como apelidos do mesmo perfil
    for antigo, novo in (apelidos.items() if isinstance(apelidos, dict) else []):
        if not antigo.startswith("_") and novo in perfis:
            perfis[antigo] = perfis[novo]
    desta_vez = {}

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        todas_as_chaves = ["API_MINIMAX", "API_KIMI_K", "API_DEEPSEEK", "API_GATEWAY", "API_ANTHROPIC", "ASSINATURA_MINIMAX", "ASSINATURA_KIMI"]
        escrever_chaves_de_mentira(todas_as_chaves)
        ambiente = dict(AMBIENTE)
        ambiente_sem_deepseek = dict(AMBIENTE)
        os.environ["DELTA11_PULSO_CASA"] = CASA_DE_MENTIRA  # para as funções do módulo, chamadas aqui dentro

        # (a) Os perfis: cada nome e endereço tem fonte oficial e data, ou diz que não foi conferido.
        def perfis_completos() -> bool:
            esperados = {"claude", "deepseek-api", "minimax-api", "minimax-assinatura", "kimi-api", "kimi-assinatura", "glm-assinatura", "gateway"}
            if set(atuais) != esperados or {a: n for a, n in apelidos.items() if not a.startswith("_")} != {"minimax": "minimax-api", "kimi": "kimi-api", "glm": "glm-assinatura", "deepseek": "deepseek-api"}:
                return False
            for nome in atuais:
                perfil = perfis[nome]
                fonte, lido_em = str(perfil.get("fonte", "")), str(perfil.get("lido_em", ""))
                if perfil.get("conferido") is False:
                    if not str(perfil.get("motivo", "")).strip():
                        return False
                elif not (fonte.startswith("https://") and re.fullmatch(r"\d{4}-\d{2}-\d{2}", lido_em)):
                    return False
                if nome in ("claude", "gateway"):
                    continue  # o claude não troca nada; o gateway pede o endereço e os modelos na linha de comando
                if not (str(perfil.get("endereco", "")).startswith("https://") and str(perfil.get("entrada_do_cofre", "")).strip()
                        and all(str(perfil.get(c, "")).strip() for c in ("modelo_forte", "modelo_medio", "modelo_leve"))):
                    return False
            return bool(str(perfis["gateway"].get("entrada_do_cofre", "")).strip())
        tentar("a) cada perfil (claude, deepseek-api, minimax-api, minimax-assinatura, kimi-api, kimi-assinatura, glm-assinatura, gateway; e os apelidos minimax, kimi, glm, deepseek) tem a fonte oficial e a data (ou diz que não foi conferido), e os de fornecedor têm endereço https, três modelos e a entrada do cofre",
               perfis_completos)

        # (b) Aplicar um perfil: as variáveis certas, o comando do cofre, e nada com cara de chave.
        pasta_b = tmp / "produto-b"
        (pasta_b / ".claude").mkdir(parents=True)
        (pasta_b / ".claude" / "settings.local.json").write_text(json.dumps({"permissions": {"allow": ["Bash(ls)"]}, "env": {"PATH": "/usr/bin"}}), encoding="utf-8")

        def aplicar_deepseek() -> bool:
            modulo = carregar_modulo()
            resumo = modulo.aplicar_perfil_de_ia(pasta_b, "deepseek")
            local = ler(pasta_b / ".claude" / "settings.local.json")
            texto = (pasta_b / ".claude" / "settings.local.json").read_text(encoding="utf-8")
            ambiente_local, perfil = local.get("env", {}), perfis["deepseek"]
            desta_vez["resumo_b"] = str(resumo)
            return (ambiente_local.get("ANTHROPIC_BASE_URL") == perfil["endereco"] and ambiente_local.get("ANTHROPIC_MODEL") == perfil["modelo_forte"]
                    and ambiente_local.get("ANTHROPIC_DEFAULT_OPUS_MODEL") == perfil["modelo_forte"]
                    and ambiente_local.get("ANTHROPIC_DEFAULT_SONNET_MODEL") == perfil["modelo_medio"]
                    and ambiente_local.get("ANTHROPIC_DEFAULT_HAIKU_MODEL") == perfil["modelo_leve"]
                    and ambiente_local.get("CLAUDE_CODE_SUBAGENT_MODEL") == perfil["modelo_medio"]
                    and ambiente_local.get("PATH") == "/usr/bin" and local.get("permissions") == {"allow": ["Bash(ls)"]}
                    and "chave-do-cofre.py" in str(local.get("apiKeyHelper")) and "API_DEEPSEEK" in str(local.get("apiKeyHelper")))
        tentar("b) aplicar o DeepSeek escreve o endereço, os modelos de cada apelido e o apiKeyHelper, e mantém o que já estava na configuração local", aplicar_deepseek)

        def sem_chave_no_arquivo() -> bool:
            texto = (pasta_b / ".claude" / "settings.local.json").read_text(encoding="utf-8")
            return (not tem_cara_de_chave(texto) and VALOR_FALSO not in texto and "ANTHROPIC_API_KEY" not in texto and "ANTHROPIC_AUTH_TOKEN" not in texto
                    and VALOR_FALSO not in desta_vez.get("resumo_b", VALOR_FALSO))
        tentar("b) o arquivo não tem nada com cara de chave (sk-..., mais de 30 letras e números seguidos, nem o valor do cofre) nem ANTHROPIC_API_KEY/ANTHROPIC_AUTH_TOKEN", sem_chave_no_arquivo)

        def ajudante_imprime_so_a_chave() -> bool:
            feito = subprocess.run([sys.executable, "-B", str(AJUDANTE), "API_DEEPSEEK"], capture_output=True, text=True, env=ambiente, encoding="utf-8")
            ausente = subprocess.run([sys.executable, "-B", str(AJUDANTE), "API_NAO_EXISTE"], capture_output=True, text=True, env=ambiente, encoding="utf-8")
            return feito.returncode == 0 and feito.stdout.strip() == VALOR_FALSO + "API_DEEPSEEK" and ausente.returncode != 0 and not ausente.stdout.strip()
        tentar("b) o ajudante do cofre imprime só a chave (e nada na saída quando a chave não existe, com erro)", ajudante_imprime_so_a_chave)

        # (c) Instalação de verdade com o Claude; depois DeepSeek; depois de volta ao Claude: a configuração local volta ao que era.
        esteira_marca = Path(os.environ.get("DELTA11_PULSO_DA_ESTEIRA_FEITO") or "/nenhuma")
        digital = hashlib.sha256((MOTOR / "esteira" / "esteira").read_bytes() + (MOTOR / "esteira" / "esteira.py").read_bytes() + (FERRAMENTAS / "testar-esteira.py").read_bytes()).hexdigest()
        if not (esteira_marca.name == ".pulso-da-esteira-passou" and esteira_marca.is_file() and esteira_marca.read_text(encoding="utf-8").strip() == digital):
            esteira = subprocess.run([sys.executable, "-I", "-B", str(FERRAMENTAS / "testar-esteira.py")], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8")
            conferir("a esteira do motor passa no pulso dela (o instalador só instala com ela passando)", esteira.returncode == 0)
            esteira_marca = tmp / ".pulso-da-esteira-passou"
            if esteira.returncode == 0:
                esteira_marca.write_text(digital, encoding="utf-8")
        ambiente["DELTA11_PULSO_DA_ESTEIRA_FEITO"] = str(esteira_marca)
        ambiente_sem_deepseek["DELTA11_PULSO_DA_ESTEIRA_FEITO"] = str(esteira_marca)
        especificacao_das_marcas = importlib.util.spec_from_file_location("marcas_dos_pulsos", FERRAMENTAS / "marcas_dos_pulsos.py")
        marcas_dos_pulsos = importlib.util.module_from_spec(especificacao_das_marcas)
        especificacao_das_marcas.loader.exec_module(marcas_dos_pulsos)
        marcas, _ = marcas_dos_pulsos.preparar(tmp, AMBIENTE, conferir)  # no Windows: a trava, a tela, os agentes e o cercado uma vez; fora dele, vazio
        ambiente.update(marcas)
        ambiente_sem_deepseek.update(marcas)

        produto = tmp / "produto"
        feito = rodar(str(INSTALAR), str(produto), ambiente=ambiente)
        conferir("instalar sem --ia instala com o Claude (o padrão) e não escreve variável nem apiKeyHelper de IA", feito.returncode == 0
                 and not any(v in ler(produto / ".claude" / "settings.local.json").get("env", {}) for v in VARIAVEIS_DA_IA)
                 and "apiKeyHelper" not in ler(produto / ".claude" / "settings.local.json")
                 and json.loads((produto / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("ia") == "claude")
        local_do_claude = ler(produto / ".claude" / "settings.local.json") if (produto / ".claude" / "settings.local.json").is_file() else {}
        trocou = rodar(str(TROCAR), str(produto), "deepseek", ambiente=ambiente)
        local_deepseek = ler(produto / ".claude" / "settings.local.json") if (produto / ".claude" / "settings.local.json").is_file() else {}
        saida = trocou.stdout
        tentar("c) trocar-ia.py para o DeepSeek diz a IA, os modelos, a fonte e a data lidas, que a chave vem na hora do arquivo de chaves do Delta-11, e que é preciso fechar e abrir a conversa",
               lambda: trocou.returncode == 0 and saida.startswith("OK — a IA deste produto agora é DeepSeek") and perfis["deepseek"]["modelo_forte"] in saida
               and perfis["deepseek"]["lido_em"] in saida and "API_DEEPSEEK" in saida and "chaves-das-ias.env" in saida and "nada dela foi gravado no produto" in saida
               and "Feche e abra a conversa" in saida and "a qualidade do trabalho é a da IA escolhida" in saida
               and local_deepseek.get("env", {}).get("ANTHROPIC_BASE_URL") == perfis["deepseek"]["endereco"]
               and json.loads((produto / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("ia") == "deepseek")
        trocou_de_volta = rodar(str(TROCAR), str(produto), "claude", ambiente=ambiente)
        local_de_volta = ler(produto / ".claude" / "settings.local.json") if (produto / ".claude" / "settings.local.json").is_file() else {}
        tentar("c) voltar para o claude deixa o settings.local.json igual ao de antes (como JSON) e a VERSAO diz claude",
               lambda: trocou_de_volta.returncode == 0 and local_de_volta == local_do_claude and local_do_claude != {}
               and json.loads((produto / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("ia") == "claude")
        status = subprocess.run(["git", "-C", str(produto), "status", "--short"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout
        trocou = rodar(str(TROCAR), str(produto), "deepseek", ambiente=ambiente)
        status_com_ia = subprocess.run(["git", "-C", str(produto), "status", "--short"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout
        ignorado = subprocess.run(["git", "-C", str(produto), "check-ignore", "-q", ".claude/settings.local.json"], env=AMBIENTE).returncode == 0
        rastreados = subprocess.run(["git", "-C", str(produto), "ls-files"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout.split()
        tentar("e) o .gitignore do produto ignora .claude/settings.local.json; com a IA trocada, o git status não o lista (nem deixa a pasta suja) e ele não está no git",
               lambda: trocou.returncode == 0 and ignorado and ".claude/settings.local.json" not in status_com_ia and ".claude/settings.local.json" not in rastreados
               and not status.strip() and not status_com_ia.strip())

        # (d) A atualização mantém a IA da pasta; com --ia claude, volta; (h) as proteções continuam.
        produto_minimax = tmp / "produto-minimax"
        feito = rodar(str(INSTALAR), "--ia", "minimax", str(produto_minimax), ambiente=ambiente)
        arquivo_local = produto_minimax / ".claude" / "settings.local.json"
        local_minimax = ler(arquivo_local) if arquivo_local.is_file() else {}
        desta_vez["detalhe"] = {"saiu": feito.returncode, "ANTHROPIC_BASE_URL": local_minimax.get("env", {}).get("ANTHROPIC_BASE_URL"), "o endereço esperado": perfis["minimax"]["endereco"],
                                "apiKeyHelper": local_minimax.get("apiKeyHelper"), "ia na VERSAO": (json.loads((produto_minimax / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("ia")
                                                                                   if (produto_minimax / ".delta-11/motor/VERSAO").is_file() else None),
                                "o que parece chave": o_que_parece_chave(arquivo_local.read_text(encoding="utf-8") if arquivo_local.is_file() else ""),
                                "`ia: minimax` na saída": "ia: minimax" in feito.stdout}
        tentar("d) instalar com --ia minimax grava o MiniMax na configuração local e na VERSAO (campo ia), sem chave em arquivo",
               lambda: feito.returncode == 0 and local_minimax.get("env", {}).get("ANTHROPIC_BASE_URL") == perfis["minimax"]["endereco"]
               and "API_MINIMAX" in str(local_minimax.get("apiKeyHelper")) and json.loads((produto_minimax / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("ia") == "minimax"
               and not tem_cara_de_chave(arquivo_local.read_text(encoding="utf-8")) and "ia: minimax" in feito.stdout)
        if arquivo_local.is_file():
            com_fork = ler(arquivo_local)
            com_fork["env"]["CLAUDE_CODE_FORK_SUBAGENT"] = "1"  # algo que o instalador tira de propósito
            arquivo_local.write_text(json.dumps(com_fork), encoding="utf-8")
        atualizou = rodar(str(INSTALAR), "--atualizar", str(produto_minimax), ambiente=ambiente)
        local_depois = ler(arquivo_local) if arquivo_local.is_file() else {}
        tentar("d) --atualizar sem --ia mantém o MiniMax (variáveis, apiKeyHelper e a VERSAO)",
               lambda: atualizou.returncode == 0 and local_depois.get("env", {}).get("ANTHROPIC_BASE_URL") == perfis["minimax"]["endereco"]
               and local_depois.get("env", {}).get("ANTHROPIC_DEFAULT_OPUS_MODEL") == perfis["minimax"]["modelo_forte"]
               and "API_MINIMAX" in str(local_depois.get("apiKeyHelper"))
               and json.loads((produto_minimax / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("ia") == "minimax")
        desta_vez["detalhe"] = {"saiu": atualizou.returncode, "FORK_SUBAGENT ficou": "CLAUDE_CODE_FORK_SUBAGENT" in local_depois.get("env", {}),
                                "o CLAUDE.md pessoal em claudeMdExcludes": (Path.home() / ".claude" / "CLAUDE.md").as_posix() in local_depois.get("claudeMdExcludes", []),
                                "o PATH ficou": bool(local_depois.get("env", {}).get("PATH"))}
        tentar("h) depois de aplicar um perfil, a atualização ainda tira CLAUDE_CODE_FORK_SUBAGENT e mantém as instruções pessoais fora da conversa (claudeMdExcludes) e o caminho de busca",
               lambda: "CLAUDE_CODE_FORK_SUBAGENT" not in local_depois.get("env", {}) and (Path.home() / ".claude" / "CLAUDE.md").as_posix() in local_depois.get("claudeMdExcludes", [])
               and bool(local_depois.get("env", {}).get("PATH")))
        voltou = rodar(str(INSTALAR), "--atualizar", "--ia", "claude", str(produto_minimax), ambiente=ambiente)
        local_claude = ler(arquivo_local) if arquivo_local.is_file() else {}
        tentar("d) --atualizar --ia claude volta ao Claude (sem variáveis de IA nem apiKeyHelper; VERSAO diz claude)",
               lambda: voltou.returncode == 0 and not any(v in local_claude.get("env", {}) for v in VARIAVEIS_DA_IA) and "apiKeyHelper" not in local_claude
               and json.loads((produto_minimax / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("ia") == "claude" and bool(local_claude.get("env", {}).get("PATH")))

        # (f) As recusas: gateway sem endereço, perfil desconhecido, pasta sem o v7. Nada é mexido.
        antes = (produto / ".claude" / "settings.local.json").read_text(encoding="utf-8")
        sem_endereco = rodar(str(TROCAR), str(produto), "gateway", ambiente=ambiente)
        desconhecido = rodar(str(TROCAR), str(produto), "gpt-nao-existe", ambiente=ambiente)
        sem_v7 = tmp / "pasta-sem-v7"
        sem_v7.mkdir()
        sem_v7_feito = rodar(str(TROCAR), str(sem_v7), "deepseek", ambiente=ambiente)
        tentar("f) o gateway sem endereço e sem os três modelos recusa com frase clara, sem mexer em nada",
               lambda: sem_endereco.returncode != 0 and "gateway" in sem_endereco.stdout and "--endereco" in sem_endereco.stdout and "--modelo-forte" in sem_endereco.stdout
               and (produto / ".claude" / "settings.local.json").read_text(encoding="utf-8") == antes)
        tentar("f) um perfil desconhecido recusa listando os conhecidos, sem mexer em nada",
               lambda: desconhecido.returncode != 0 and all(n in desconhecido.stdout for n in ("claude", "deepseek", "minimax", "kimi", "glm", "gateway"))
               and (produto / ".claude" / "settings.local.json").read_text(encoding="utf-8") == antes)
        tentar("f) trocar a IA de uma pasta sem o v7 recusa e não cria nada", lambda: sem_v7_feito.returncode != 0 and "v7" in sem_v7_feito.stdout and not (sem_v7 / ".claude").exists())
        gateway = rodar(str(TROCAR), str(produto), "gateway", "--endereco", "https://gateway.exemplo.invalid/anthropic", "--modelo-forte", "forte-x",
                        "--modelo-medio", "medio-y", "--modelo-leve", "leve-z", ambiente=ambiente)
        local_gateway = ler(produto / ".claude" / "settings.local.json")
        tentar("f) o gateway com endereço e os três modelos escreve o que foi dito (a chave vem da entrada API_GATEWAY)",
               lambda: gateway.returncode == 0 and local_gateway["env"]["ANTHROPIC_BASE_URL"] == "https://gateway.exemplo.invalid/anthropic"
               and local_gateway["env"]["ANTHROPIC_DEFAULT_OPUS_MODEL"] == "forte-x" and local_gateway["env"]["ANTHROPIC_DEFAULT_SONNET_MODEL"] == "medio-y"
               and local_gateway["env"]["ANTHROPIC_DEFAULT_HAIKU_MODEL"] == "leve-z" and "API_GATEWAY" in local_gateway["apiKeyHelper"])
        instalar_desconhecido = rodar(str(INSTALAR), "--ia", "gpt-nao-existe", str(tmp / "produto-ia-desconhecida"), ambiente=ambiente)
        instalar_gateway_vazio = rodar(str(INSTALAR), "--ia", "gateway", str(tmp / "produto-gateway-vazio"), ambiente=ambiente)
        tentar("f) o instalador também recusa --ia desconhecido e gateway sem endereço, antes de mexer na pasta",
               lambda: instalar_desconhecido.returncode != 0 and "minimax" in instalar_desconhecido.stdout and not (tmp / "produto-ia-desconhecida").exists()
               and instalar_gateway_vazio.returncode != 0 and "--endereco" in instalar_gateway_vazio.stdout and not (tmp / "produto-gateway-vazio").exists())

        # (g) Chave ausente do cofre: a frase combinada, e nada é mexido.
        trocar_de_volta = rodar(str(TROCAR), str(produto), "claude", ambiente=ambiente)
        antes = (produto / ".claude" / "settings.local.json").read_text(encoding="utf-8")
        escrever_chaves_de_mentira(["API_MINIMAX", "API_KIMI_K"])  # o arquivo de chaves sem a do DeepSeek, só para estes dois
        sem_chave = rodar(str(TROCAR), str(produto), "deepseek", ambiente=ambiente_sem_deepseek)
        instalar_sem_chave = rodar(str(INSTALAR), "--ia", "deepseek", str(tmp / "produto-sem-chave"), ambiente=ambiente_sem_deepseek)
        escrever_chaves_de_mentira(todas_as_chaves)
        tentar("g) chave ausente no cofre: o trocar-ia.py recusa com a frase combinada e não muda a configuração",
               lambda: trocar_de_volta.returncode == 0 and sem_chave.returncode != 0 and FRASE_DA_CHAVE_AUSENTE in sem_chave.stdout
               and (produto / ".claude" / "settings.local.json").read_text(encoding="utf-8") == antes)
        tentar("g) chave ausente no cofre: o instalador recusa com a mesma frase, antes de mexer na pasta",
               lambda: instalar_sem_chave.returncode != 0 and FRASE_DA_CHAVE_AUSENTE in instalar_sem_chave.stdout and not (tmp / "produto-sem-chave").exists())

        # Perfil não conferido na fonte oficial: o trocar-ia.py avisa o dono.
        nao_conferido = tmp / "perfis-nao-conferidos.json"
        if perfis:
            copia = json.loads(json.dumps(perfis))
            copia["kimi"].pop("lido_em", None)
            copia["kimi"]["conferido"] = False
            copia["kimi"]["motivo"] = "a página oficial não foi achada"
            nao_conferido.write_text(json.dumps(copia), encoding="utf-8")
        trocou = rodar(str(TROCAR), str(produto), "kimi", ambiente={**ambiente, "DELTA11_PERFIS_DE_IA": str(nao_conferido)})
        tentar("um perfil com `conferido: false` funciona, mas o trocar-ia.py avisa o dono, com o motivo",
               lambda: trocou.returncode == 0 and "AVISO" in trocou.stdout and "a página oficial não foi achada" in trocou.stdout)

        # Etapa 4 — Kilo: a IA de cada papel também vai para as páginas do Kilo do produto (`.kilo/agents/`), na instalação e na troca.
        produto_do_kilo = tmp / "produto-com-a-porta-do-kilo"
        instalado_no_kilo = rodar(str(INSTALAR), "--portas", "claude-code,kilo", "--ia", "minimax", str(produto_do_kilo), ambiente=ambiente)

        def modelos_no_kilo(pasta: Path) -> list[str]:
            return sorted(set(re.findall(r"^model: (.+)$", "".join(a.read_text(encoding="utf-8") for a in (pasta / ".kilo" / "agents").glob("*.md")), re.M)))
        tentar("kilo) a instalação com `--ia minimax` põe `model: minimax/MiniMax-M3.1-Flash` nas 16 páginas do Kilo, e a chave não vai para arquivo",
               lambda: instalado_no_kilo.returncode == 0 and modelos_no_kilo(produto_do_kilo) == ["minimax/MiniMax-M3.1-Flash"]
               and sum("\nmodel: " in a.read_text(encoding="utf-8") for a in (produto_do_kilo / ".kilo" / "agents").glob("*.md")) == 16
               and not any(VALOR_FALSO in a.read_text(encoding="utf-8", errors="replace") for a in produto_do_kilo.rglob("*") if a.is_file() and ".git/" not in a.as_posix()))
        trocado_no_kilo = rodar(str(TROCAR), str(produto_do_kilo), "deepseek", ambiente=ambiente)
        tentar("kilo) trocar-ia.py para o DeepSeek troca o modelo nas páginas do Kilo (forte e médio), diz isso, e deixa a pasta limpa no git",
               lambda: trocado_no_kilo.returncode == 0 and modelos_no_kilo(produto_do_kilo) == ["deepseek/deepseek-flash", "deepseek/deepseek-v4-pro"] and "Kilo" in trocado_no_kilo.stdout
               and subprocess.run(["git", "-C", str(produto_do_kilo), "status", "--porcelain", "--", ".kilo"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout.strip() == "")
        voltou_no_kilo = rodar(str(TROCAR), str(produto_do_kilo), "claude", ambiente=ambiente)
        tentar("kilo) voltar ao claude tira o `model:` das páginas do Kilo (o modelo volta a ser o que o dono escolhe dentro do Kilo)",
               lambda: voltou_no_kilo.returncode == 0 and modelos_no_kilo(produto_do_kilo) == [])
        sem_o_kilo = tmp / "produto-sem-a-porta-do-kilo"
        rodar(str(INSTALAR), "--portas", "claude-code", str(sem_o_kilo), ambiente=ambiente)
        trocado_sem_o_kilo = rodar(str(TROCAR), str(sem_o_kilo), "deepseek", ambiente=ambiente)
        tentar("kilo) trocar a IA de um produto sem a porta do Kilo não cria `.kilo/` nem fala do Kilo",
               lambda: trocado_sem_o_kilo.returncode == 0 and not (sem_o_kilo / ".kilo").exists() and "Kilo" not in trocado_sem_o_kilo.stdout)

        # (i) Os dois jeitos de cada IA (a regra do Rafa, 2026-11-20), com nomes que dizem quem paga; os nomes antigos continuam valendo.
        tentar("i) MiniMax e Kimi têm os dois jeitos (minimax-assinatura e minimax-api, kimi-assinatura e kimi-api), a chave do plano mora em ASSINATURA_<MARCA>, e os nomes antigos são o mesmo perfil",
               lambda: perfis["minimax-assinatura"]["entrada_do_cofre"] == "ASSINATURA_MINIMAX" and perfis["kimi-assinatura"]["entrada_do_cofre"] == "ASSINATURA_KIMI"
               and perfis["minimax-api"]["entrada_do_cofre"] == "API_MINIMAX" and perfis["kimi-api"]["entrada_do_cofre"] == "API_KIMI_K"
               and perfis["minimax-assinatura"]["endereco"] == perfis["minimax-api"]["endereco"] and perfis["kimi-assinatura"]["endereco"] != perfis["kimi-api"]["endereco"]
               and perfis["minimax"] is perfis["minimax-api"] and perfis["deepseek"] is perfis["deepseek-api"] and "claude-chave" not in perfis)
        produto_dos_jeitos = tmp / "produto-dos-dois-jeitos"
        rodar(str(INSTALAR), str(produto_dos_jeitos), ambiente=ambiente)
        arquivo_dos_jeitos = produto_dos_jeitos / ".claude" / "settings.local.json"
        for perfil_do_plano in ("minimax-assinatura", "kimi-assinatura"):
            pelo_plano = rodar(str(TROCAR), str(produto_dos_jeitos), perfil_do_plano, ambiente=ambiente)
            local_do_plano = ler(arquivo_dos_jeitos) if arquivo_dos_jeitos.is_file() else {}
            dados_do_plano = perfis[perfil_do_plano]
            desta_vez["detalhe"] = {"saiu": pelo_plano.returncode, "disse": pelo_plano.stdout[-600:], "local": local_do_plano}
            tentar(f"i) {perfil_do_plano} escreve o endereço do plano, os três modelos e o apiKeyHelper com {dados_do_plano['entrada_do_cofre']}, sem nada com cara de chave",
                   lambda: pelo_plano.returncode == 0 and local_do_plano.get("env", {}).get("ANTHROPIC_BASE_URL") == dados_do_plano["endereco"]
                   and local_do_plano.get("env", {}).get("ANTHROPIC_DEFAULT_OPUS_MODEL") == dados_do_plano["modelo_forte"]
                   and local_do_plano.get("env", {}).get("ANTHROPIC_DEFAULT_HAIKU_MODEL") == dados_do_plano["modelo_leve"]
                   and dados_do_plano["entrada_do_cofre"] in str(local_do_plano.get("apiKeyHelper"))
                   and not tem_cara_de_chave(arquivo_dos_jeitos.read_text(encoding="utf-8"))
                   and json.loads((produto_dos_jeitos / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("ia") == perfil_do_plano)
        pelo_nome_antigo = rodar(str(TROCAR), str(produto_dos_jeitos), "minimax", ambiente=ambiente)
        tentar("i) o nome antigo (minimax) ainda funciona e escreve o mesmo que minimax-api",
               lambda: pelo_nome_antigo.returncode == 0 and (ler(arquivo_dos_jeitos) if arquivo_dos_jeitos.is_file() else {}).get("env", {}).get("ANTHROPIC_BASE_URL") == perfis["minimax-api"]["endereco"]
               and "API_MINIMAX" in str(ler(arquivo_dos_jeitos).get("apiKeyHelper")))
        desconhecido = rodar(str(TROCAR), str(produto_dos_jeitos), "claude-chave", ambiente=ambiente)
        tentar("i) um perfil que não existe mais (claude-chave) recusa listando só os nomes de agora, sem os apelidos",
               lambda: desconhecido.returncode != 0 and "minimax-assinatura" in desconhecido.stdout and ", minimax," not in desconhecido.stdout)

        # (j) O aluno: um Mac (ou Windows) com a chave só no arquivo de chaves do Delta-11, numa casa sem nada.
        casa_do_aluno = tmp / "casa-do-aluno"
        (casa_do_aluno / "bin").mkdir(parents=True)
        (casa_do_aluno / ".pulso-de-mentira").write_text("", encoding="utf-8")
        ambiente_do_aluno = dict(AMBIENTE)
        ambiente_do_aluno.update({"HOME": str(casa_do_aluno), "USERPROFILE": str(casa_do_aluno), "DELTA11_PULSO_CASA": str(casa_do_aluno)})
        arquivo_de_chaves = casa_do_aluno / ".delta-11" / "chaves-das-ias.env"
        def ajudante_do_aluno(*argumentos: str, entrada_padrao: str = "") -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, "-B", str(AJUDANTE), *argumentos], capture_output=True, text=True, env=ambiente_do_aluno, encoding="utf-8", input=entrada_padrao)
        if os.name != "nt":
            ausente = ajudante_do_aluno("--existe", "ASSINATURA_MINIMAX")
            lida_ausente = ajudante_do_aluno("ASSINATURA_MINIMAX")
            tentar("j) sem o arquivo de chaves, a chave é dada como ausente (1), e a frase ensina o arquivo e o --guardar",
                   lambda: ausente.returncode == 1 and lida_ausente.returncode == 1 and not lida_ausente.stdout.strip()
                   and "chaves-das-ias.env" in lida_ausente.stderr and "--guardar ASSINATURA_MINIMAX" in lida_ausente.stderr)
        arquivo_de_chaves.parent.mkdir(parents=True, exist_ok=True)
        arquivo_de_chaves.write_text("# comentário\nexport API_DEEPSEEK = \"valor-do-aluno-deepseek\"\nASSINATURA_MINIMAX=valor-do-aluno-minimax\n\n", encoding="utf-8")
        lida = ajudante_do_aluno("ASSINATURA_MINIMAX")
        lida_com_aspas = ajudante_do_aluno("API_DEEPSEEK")
        existe = ajudante_do_aluno("--existe", "ASSINATURA_MINIMAX")
        listados = ajudante_do_aluno("--listar")
        tentar("j) com a linha no arquivo de chaves, o ajudante imprime só a chave (também com `export` e aspas), o --existe dá 0 e o --listar mostra só os nomes",
               lambda: lida.returncode == 0 and lida.stdout == "valor-do-aluno-minimax\n" and lida_com_aspas.stdout == "valor-do-aluno-deepseek\n"
               and existe.returncode == 0 and set(listados.stdout.split()) == {"API_DEEPSEEK", "ASSINATURA_MINIMAX"} and "valor" not in listados.stdout)
        guardou = ajudante_do_aluno("--guardar", "ASSINATURA_KIMI", entrada_padrao="valor-guardado-kimi\n")
        trocou_a_linha = ajudante_do_aluno("--guardar", "ASSINATURA_MINIMAX", entrada_padrao="valor-novo-minimax\n")
        texto_do_arquivo = arquivo_de_chaves.read_text(encoding="utf-8")
        permissao = oct(arquivo_de_chaves.stat().st_mode & 0o777)
        desta_vez["detalhe"] = {"guardou": guardou.returncode, "erro": guardou.stderr[-300:], "saida": guardou.stdout[-300:], "permissao": permissao}
        tentar("j) o --guardar grava a linha nova no arquivo de chaves, troca a que já existia (sem duplicar), mantém as outras, e deixa o arquivo só para o dono (600) — e não imprime a chave",
               lambda: guardou.returncode == 0 and trocou_a_linha.returncode == 0 and "ASSINATURA_KIMI=valor-guardado-kimi" in texto_do_arquivo
               and texto_do_arquivo.count("ASSINATURA_MINIMAX=") == 1 and "ASSINATURA_MINIMAX=valor-novo-minimax" in texto_do_arquivo
               and "valor-do-aluno-deepseek" in texto_do_arquivo and (os.name == "nt" or permissao == "0o600")
               and "valor-guardado-kimi" not in guardou.stdout and "valor-novo-minimax" not in trocou_a_linha.stdout)
        # O instalador acha a chave no arquivo: uma casa de mentira com o arquivo, e um cofre que NÃO tem a entrada (o arquivo vem primeiro).
        casa_com_arquivo = tmp / "casa-com-o-arquivo-de-chaves"
        (casa_com_arquivo / ".delta-11").mkdir(parents=True)
        (casa_com_arquivo / ".pulso-de-mentira").write_text("", encoding="utf-8")
        (casa_com_arquivo / ".delta-11" / "chaves-das-ias.env").write_text("ASSINATURA_MINIMAX=valor-do-arquivo-minimax\n", encoding="utf-8")
        produto_do_aluno = tmp / "produto-do-aluno"
        instalou_o_aluno = rodar(str(INSTALAR), "--ia", "minimax-assinatura", str(produto_do_aluno),
                                 ambiente={**ambiente_sem_deepseek, "DELTA11_PULSO_CASA": str(casa_com_arquivo)})
        local_do_aluno = produto_do_aluno / ".claude" / "settings.local.json"
        desta_vez["detalhe"] = {"saiu": instalou_o_aluno.returncode, "disse": instalou_o_aluno.stdout[-700:], "erro": instalou_o_aluno.stderr[-300:]}
        tentar("j) com a chave só no arquivo de chaves (o cofre não a tem), o instalador aceita --ia minimax-assinatura, e a configuração local tem só o comando (nada do valor)",
               lambda: instalou_o_aluno.returncode == 0 and local_do_aluno.is_file() and "ASSINATURA_MINIMAX" in str(ler(local_do_aluno).get("apiKeyHelper"))
               and "valor-do-arquivo-minimax" not in local_do_aluno.read_text(encoding="utf-8"))

    if falhas:
        print(f"PULSO DOS PERFIS DE IA FALHOU — {len(falhas)}: " + "; ".join(falhas))
        return 1
    print("PULSO DOS PERFIS DE IA OK — a IA de cada produto troca por perfil, a chave nunca vai para arquivo, e as proteções do instalador ficam.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
