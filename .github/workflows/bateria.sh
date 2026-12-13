#!/usr/bin/env bash
# A bateria do Delta-11 v7 numa máquina do GitHub (Linux, Mac ou Windows), para o teste dos três sistemas da Formação (pulsos.yml).
# Este arquivo é escrito pela publicação do Delta-11 a cada versão: não o edite aqui.
# Quem roda os pulsos é v7/02-regras/ferramentas/rodar-pulsos.py, o mesmo dos ganchos de gravação (a lista dos pulsos mora só nele):
# todos ao mesmo tempo, cada um na sua saída (saidas/<pulso>.txt), nenhum derruba os outros. Aqui sem memória: o GitHub roda tudo,
# e é ele que pega o que muda fora dos arquivos (versões do node, do Codex, do sistema). Sai com 1 se algum falhou.
set -u
mkdir -p saidas
git config core.hooksPath v7/02-regras/ferramentas/ganchos  # o vigia das regras confere que o gancho de gravação está ligado
python -I -B v7/02-regras/ferramentas/rodar-pulsos.py --sem-memoria --saidas saidas --resumo "${GITHUB_STEP_SUMMARY:-}"
