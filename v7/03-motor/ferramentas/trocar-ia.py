#!/usr/bin/env python3
"""Troca a IA (o "cérebro") de um produto que já tem o Delta-11 v7 instalado. Cada IA entra pela assinatura ou pela chave da API:
  claude (o login do próprio Claude Code: a conta do Claude, que é a assinatura, ou a conta do Console da Anthropic, que é a chave)
  minimax-assinatura (o M Plan do MiniMax)                    minimax-api (a chave do MiniMax paga por uso)
  kimi-assinatura (o plano de membro do Kimi Code)            kimi-api (a chave da plataforma da Moonshot, paga por uso)
  glm-assinatura (o GLM Coding Plan)                          deepseek-api (só pela chave: a DeepSeek não vende assinatura)
  gateway (qualquer porta compatível com a API da Anthropic)
Os nomes antigos minimax, kimi, glm e deepseek continuam valendo (são os mesmos perfis).
A chave fica no arquivo de chaves do Delta-11, ~/.delta-11/chaves-das-ias.env (fora dos produtos), com o nome que a tabela de perfis diz.

Uso: python3 trocar-ia.py <pasta-do-produto> <perfil>
     python3 trocar-ia.py <pasta-do-produto> <perfil> --entrada-do-cofre <NOME>   (a chave guardada no cofre com outro nome)
     python3 trocar-ia.py <pasta-do-produto> gateway --endereco <URL> --modelo-forte <nome> --modelo-medio <nome> --modelo-leve <nome> [--entrada-do-cofre <NOME>]

Escreve a IA em `.claude/settings.local.json` do produto (que fica fora do git) com o mesmo código do `instalar.py --ia`, e diz o perfil
na `.delta-11/motor/VERSAO` (um commit só com esse arquivo). A chave não vai para o produto: vem na hora do arquivo de chaves do Delta-11 (`~/.delta-11/chaves-das-ias.env`), pelo `apiKeyHelper`.
Os perfis, os endereços, os nomes de modelo e a fonte oficial de cada um estão em agentes/perfis-de-ia.json.
"""
from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path

FERRAMENTAS = Path(__file__).resolve().parent


def carregar_perfil_de_ia():
    especificacao = importlib.util.spec_from_file_location("perfil_de_ia", FERRAMENTAS / "perfil_de_ia.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def recusar(motivo: str) -> int:
    print(f"ERRO: {motivo}\nNada foi mudado.")
    return 1


def guardar_a_versao_no_git(destino: Path, perfil: str) -> None:
    """Só a VERSAO entra no commit (a configuração local fica fora do git); sem git ou sem mudança, não faz nada."""
    versao = ".delta-11/motor/VERSAO"
    if subprocess.run(["git", "-C", str(destino), "ls-files", "--error-unmatch", versao], capture_output=True).returncode != 0:
        return
    if subprocess.run(["git", "-C", str(destino), "diff", "--quiet", "--", versao], capture_output=True).returncode == 0:
        return
    subprocess.run(["git", "-C", str(destino), "add", "--", versao], capture_output=True)
    subprocess.run(["git", "-C", str(destino), "commit", "-q", "-m", f"Delta-11 v7: a IA do produto agora é {perfil}", "--", versao], capture_output=True)


# Etapa 4 — Kilo: o modelo de cada papel mora nas páginas do Kilo do produto (`.kilo/agents/`), que o git guarda; a troca de IA as regrava e guarda no git.
def trocar_o_modelo_no_kilo(destino: Path, perfil: str, modulo) -> list[str]:
    """Devolve os papéis que ficaram com modelo no Kilo (vazio se o produto não tem a porta do Kilo ou o perfil não tem fornecedor no Kilo)."""
    paginas = destino / ".kilo" / "agents"
    if not paginas.is_dir():
        return []
    especificacao = importlib.util.spec_from_file_location("porta_do_kilo", FERRAMENTAS / "porta_do_kilo.py")
    kilo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(kilo)
    papeis = kilo.aplicar_a_ia(paginas, FERRAMENTAS.parent / "agentes", perfil, modulo.carregar_perfis())
    if subprocess.run(["git", "-C", str(destino), "ls-files", "--error-unmatch", ".kilo/agents/atlas.md"], capture_output=True).returncode == 0 \
            and subprocess.run(["git", "-C", str(destino), "diff", "--quiet", "--", ".kilo/agents"], capture_output=True).returncode != 0:
        subprocess.run(["git", "-C", str(destino), "add", "--", ".kilo/agents"], capture_output=True)
        subprocess.run(["git", "-C", str(destino), "commit", "-q", "-m", f"Delta-11 v7: o modelo dos agentes do Kilo agora é o da IA {perfil}", "--", ".kilo/agents"], capture_output=True)
    return papeis


def main() -> int:
    for fluxo in (sys.stdout, sys.stderr):  # no Windows o padrão do cano é cp1252: as frases com acento saem em UTF-8, como as do instalador
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    leitor = argparse.ArgumentParser(add_help=False)
    leitor.add_argument("pasta", nargs="?")
    leitor.add_argument("perfil", nargs="?")
    leitor.add_argument("--endereco", default="")
    leitor.add_argument("--modelo-forte", default="")
    leitor.add_argument("--modelo-medio", default="")
    leitor.add_argument("--modelo-leve", default="")
    leitor.add_argument("--entrada-do-cofre", default="")
    pedido, sobrou = leitor.parse_known_args()
    if not pedido.pasta or not pedido.perfil or sobrou:
        print(__doc__)
        return 2
    modulo = carregar_perfil_de_ia()
    destino = Path(pedido.pasta).expanduser().resolve()
    try:
        marca = modulo.arquivo_da_versao(destino)
        if not (marca.is_file() and '"delta11": "v7"' in marca.read_text(encoding="utf-8", errors="replace")):
            return recusar(f"{destino} não tem o v7 instalado (não achei .delta-11/motor/VERSAO); instale com instalar.py antes de escolher a IA.")
        resumo = modulo.aplicar_perfil_de_ia(destino, pedido.perfil, pedido.endereco, pedido.modelo_forte, pedido.modelo_medio, pedido.modelo_leve,
                                             pedido.entrada_do_cofre)
    except modulo.RecusaDePerfil as recusa:
        return recusar(str(recusa))
    modulo.gravar_ia_na_versao(destino, pedido.perfil)
    guardar_a_versao_no_git(destino, pedido.perfil)
    no_kilo = trocar_o_modelo_no_kilo(destino, pedido.perfil, modulo)  # Etapa 4 — Kilo
    if pedido.perfil == "claude":
        print("OK — a IA deste produto agora é o Claude (o login normal do Claude Code); tirei da configuração local as variáveis e o comando de chave de outra IA.")
    else:
        fonte = f"fonte lida em {resumo['lido_em']}" if resumo["lido_em"] else "fonte não conferida"
        print(f"OK — a IA deste produto agora é {resumo['nome']} (modelo forte: {resumo['modelo_forte']}, médio: {resumo['modelo_medio']}, "
              f"leve: {resumo['modelo_leve']}; {fonte}).")
        print(f"  A chave vem na hora do arquivo de chaves do Delta-11 (~/.delta-11/chaves-das-ias.env, entrada {resumo['entrada_do_cofre']}); nada dela foi gravado no produto.")
    for aviso in resumo["avisos"]:
        print(f"  AVISO: {aviso}")
    print("  Feche e abra a conversa do Claude nesta pasta para valer.")
    if no_kilo:  # Etapa 4 — Kilo
        print(f"  No Kilo, os {len(no_kilo)} papéis passaram a usar o modelo desta IA (`.kilo/agents/`); feche e abra o `delta11-kilo`. Entre com a conta e a chave dela dentro do Kilo (`/connect`).")
    print(f"  {modulo.LEMBRETE_DO_LIMITE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
