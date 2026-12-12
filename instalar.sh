#!/bin/bash

# ═══════════════════════════════════════════════════════════════
# FORMAÇÃO Δ-11 — Instalador oficial do Delta-11
# ═══════════════════════════════════════════════════════════════
#
# Instala o Delta-11 (v7) numa pasta de produto, atualiza um produto que já tem o
# Delta-11, ou passa para o v7 um projeto que ainda usa a 6.4.1.
#
# Ele chama o instalador do motor (v7/03-motor/ferramentas/instalar.py) e passa
# todos os argumentos do jeito que vieram. Funciona no Mac e no Linux (no Linux precisa
# do bubblewrap e do socat); no Windows, o comando está no v7/03-motor/GUIA-DO-WINDOWS.md
# (o WSL não instala).
#
# Como usar:
#   bash instalar.sh ~/projetos/meu-produto
#   bash instalar.sh ~/projetos/meu-produto --motor claude-code
#   bash instalar.sh --atualizar ~/projetos/meu-produto
#   bash instalar.sh --passar-do-v6 ~/projetos/projeto-antigo --ensaio
#
# Toda execução traz a versão nova (git pull) e faz o computador inteiro: acha cada projeto com o
# Delta-11, de qualquer versão, mostra a lista, pede um "pode" só e põe todos na versão nova,
# sem deixar a versão anterior para trás (a volta atrás é pelo git).
# --passar-do-v6 passa um projeto da 6.4.1 para o v7, com cópia de segurança e
# volta atrás; --ensaio só mostra o que faria, sem mudar nada.
# Todas as opções: v7/03-motor/ferramentas/instalar.py (o começo do arquivo explica cada uma).
#
# ═══════════════════════════════════════════════════════════════

set -e

RED='\033[0;31m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
INSTALADOR="$SCRIPT_DIR/v7/03-motor/ferramentas/instalar.py"

if [ ! -f "$INSTALADOR" ]; then
    echo -e "${RED}x Não achei o instalador do motor em $INSTALADOR${NC}"
    echo "  Esta pasta é a Formação Δ-11 completa? Rode: git pull"
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo -e "${RED}x O Delta-11 precisa do python3 e ele não está instalado.${NC}"
    exit 1
fi

if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
    echo -e "${RED}x O Delta-11 precisa do python3 na versão 3.9 ou mais nova (aqui: $(python3 -V 2>&1)).${NC}"
    exit 1
fi

if [ $# -eq 0 ] || [ "$1" = "-h" ] || [ "$1" = "--help" ] || [ "$1" = "--ajuda" ]; then
    sed -n '/^# Como usar:/,/^# Todas as opções/p' "$0" | sed 's/^# \{0,1\}//' | sed '$d'
    echo ""
    echo "Dê o caminho de uma pasta só para o produto (ela pode ainda não existir)."
    [ $# -eq 0 ] && exit 1
    exit 0
fi

# Sem criar __pycache__ dentro da pasta da Formação (ela é um repositório git que você atualiza com git pull)
export PYTHONDONTWRITEBYTECODE=1

exec python3 -B "$INSTALADOR" "$@"
