#!/usr/bin/env bash
# A bateria do Delta-11 v7 numa máquina do GitHub (Linux, Mac ou Windows), para o teste dos três sistemas da Formação (pulsos.yml).
# Este arquivo é escrito pela publicação do Delta-11 a cada versão: não o edite aqui.
# Um pulso por vez; nenhum derruba os outros. O resumo vai para a página da rodada; sai com 1 se algum falhou.
set -u
mkdir -p saidas
resumo="${GITHUB_STEP_SUMMARY:-/dev/stdout}"
sistema="$(uname -s)"
case "$sistema" in Darwin) nome_do_sistema="Mac" ;; Linux) nome_do_sistema="Linux" ;; *) nome_do_sistema="Windows" ;; esac
git config core.hooksPath v7/02-regras/ferramentas/ganchos  # o vigia das regras confere que o gancho de gravação está ligado
echo "## A bateria do Delta-11 v7 no $nome_do_sistema" >> "$resumo"
echo "" >> "$resumo"
echo "| Pulso | Resultado | Tempo |" >> "$resumo"
echo "|---|---|---|" >> "$resumo"
falhou=""
rodar() {
  nome="$1"; shift
  inicio=$(date +%s)
  if python -I -B "$@" > "saidas/$nome.txt" 2>&1; then r="passou"; else r="FALHOU"; falhou="$falhou $nome"; fi
  echo "| \`$nome\` | $r | $(( $(date +%s) - inicio )) s |" >> "$resumo"
  echo "$nome: $r"
}
if [ "$nome_do_sistema" = "Windows" ]; then
  rodar prova-da-juncao-do-windows v7/03-motor/ferramentas/provar-juncao-windows.py
fi
rodar conferir-regras v7/02-regras/ferramentas/conferir-regras.py
rodar montar-agentes v7/03-motor/ferramentas/montar-agentes.py --conferir
rodar testar-trava v7/03-motor/ferramentas/testar-trava.py
rodar testar-esteira v7/03-motor/ferramentas/testar-esteira.py
rodar provar-automacao v7/03-motor/ferramentas/provar-automacao.py
rodar testar-instalador v7/03-motor/ferramentas/testar-instalador.py
rodar testar-motores v7/03-motor/ferramentas/testar-motores.py
rodar testar-servidor v7/03-motor/ferramentas/testar-servidor.py
rodar testar-passagem v7/03-motor/ferramentas/testar-passagem.py
if [ "$nome_do_sistema" != "Windows" ]; then  # o teste das peças prontas ainda não sabe ler os caminhos do Windows (com "\"); lá ele não roda
  rodar testar-pecas v7/03-motor/ferramentas/testar-pecas.py
fi
rodar testar-defeitos-do-delta-11 v7/03-motor/ferramentas/testar-defeitos-do-delta-11.py  # roda nos três sistemas: o pedido de correção tem de funcionar em todos
rodar testar-cua-repl v7/03-motor/ferramentas/testar-cua-repl.py
rodar testar-conferencia v7/03-motor/ferramentas/testar-conferencia.py
rodar testar-impressao-digital v7/03-motor/ferramentas/testar-impressao-digital.py
rodar testar-portas-do-atlas v7/03-motor/ferramentas/testar-portas-do-atlas.py
rodar testar-tela-do-app v7/03-motor/ferramentas/testar-tela-do-app.py --sem-janela
if [ "$nome_do_sistema" != "Windows" ]; then  # o vigia de fora é do Mac e do Linux (o vigia de fora do Windows ainda não foi feito)
  rodar testar-vigia-de-fora v7/03-motor/ferramentas/testar-vigia-de-fora.py
fi
rodar testar-vigia v7/02-regras/ferramentas/testar-vigia.py
if [ -n "$falhou" ]; then
  echo "" >> "$resumo"
  echo "## Onde cada pulso que falhou quebrou" >> "$resumo"
  for nome in $falhou; do
    { echo ""; echo "### $nome"; echo '```'; { grep -E "ERRADO|ERRO|RECUSOU|Traceback|Error" "saidas/$nome.txt" | head -40; echo "..."; tail -15 "saidas/$nome.txt"; } | cut -c1-400; echo '```'; } >> "$resumo"
  done
  echo "FALHARAM no $nome_do_sistema:$falhou"
  exit 1
fi
echo "A bateria passou inteira no $nome_do_sistema."
