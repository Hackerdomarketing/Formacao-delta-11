#!/bin/bash
# Nome antigo do instalador do Delta-11. O instalador oficial é o instalar.sh, nesta mesma pasta.
# Este arquivo só repassa para ele, para quem ainda usa o nome antigo não ficar sem saída. Ele sai numa próxima versão.
echo "Aviso: o instalador do Delta-11 se chama instalar.sh. Da próxima vez, use: bash instalar.sh $*" >&2
exec bash "$(cd "$(dirname "$0")" && pwd -P)/instalar.sh" "$@"
