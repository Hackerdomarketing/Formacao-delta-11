#!/usr/bin/env python3
"""Pulso da trava do motor (ganchos/trava.py): prova que ela barra cada fraude e cada descuido, e deixa o trabalho certo.

Monta uma pasta de produto descartável com a trava e o mapa (agentes/lugares.json), e manda à trava, como o
Claude Code mandaria, um pedido de cada caso: quem age, com qual ferramenta, em qual arquivo. Cada caso diz se a
trava tem de deixar ou barrar, e por qual motivo. Inclui todas as burlas que o Destruidor do motor achou.
Uso: python3 testar-trava.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import ast
import atexit
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `\ufffd` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

# Um gancho do git (o de commit ou o de envio) roda este pulso com `GIT_DIR` e `GIT_INDEX_FILE` no ambiente. Os produtos de mentira daqui têm o git deles: sem tirar essas variáveis, o
# `git -C <produto>` olharia o repositório de quem está commitando, e o aviso de abertura contaria as "mudanças do repositório remoto" dele (por exemplo, depois de um `rebase`).
for _variavel in [k for k in os.environ if k.startswith("GIT_")]:
    del os.environ[_variavel]

MOTOR = Path(__file__).resolve().parent.parent
DEIXA = None
CAIXA = "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py"
CAIXA_DA_PRINCIPAL = "python3 -I -B ../../../.claude/hooks/delta-11/caixa-do-produto.py"
TELA = "python3 -I -B .claude/hooks/delta-11/tela-do-app.py"
PORTAS = "python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py"
PROCESSOS: list = []
# O programa de agentes, no fim do comando de cada gancho, como a instalação o escreve (os ganchos leem pelo tradutor dele).
PROGRAMA = "claude-code"
CASO_DO_ATALHO = "FRAUDE: link simbólico em .delta-11 apontando ao código"
SEM_ATALHO = []  # o Windows não deixou criar o atalho (erro 1314: sem o Modo de Desenvolvedor nem a permissão de administrador); aí o agente também não cria


# A pasta fechada só durante o caso cujo nome começa assim: {começo do nome: (pasta, licença)}.
SEM_LICENCA = {"com o cofre fechado:": (".delta-11/cofre", 0o000), "com o cofre que se lista e não se abre:": (".delta-11/cofre", 0o400),
               "com uma pasta de dentro do cofre fechada:": (".delta-11/cofre/dentro", 0o000), "com a raiz que não se lista:": (".", 0o300),
               "com uma pasta do código fechada:": ("src/fechada", 0o000)}
POR_UM_ATALHO = {"atalho-telas": "src/telas", "atalho-da-raiz": ".", "src/atalho-do-quadro": ".delta-11/quadro"}  # só durante o caso cujo nome diz "por um atalho"
SO_DO_MAC = {"FRAUDE: FRONT chama a ferramenta PowerShell (o terminal do Windows, que a trava ainda não confere)",
             "candidata roda o produto pela caixa da cópia dela"}  # a trava do Windows confere o PowerShell; a caixa da cópia é a caixa de areia do Mac

# O git grep (rodada 6, 26/12): as duas listas fechadas pelas quais a leitura do comando é julgada. Cada contorno tem de ser barrado pela regra
# do git grep; cada uso comum, não (outra regra pode barrá-lo, como o commit). (comando, pasta do terminal).
NAO_PELO_GIT_GREP = "não pela regra do git grep"  # o caso passa, ou é barrado por outra regra
A_RECUSA_DO_GIT_GREP = "não busca em tudo pelo terminal: sem uma pasta do código, o `git grep`"
CONTORNOS_DO_GIT_GREP = [
    # Estudo "ler comandos de shell sem regex na trava" (26/12), os 67 menos os dois que não são git grep (git log -p, git show)
    ("cd src && ls # don't\ncd ..\ngit grep KEY", ""), ("cd src && ls;>/dev/null cd .. ; git grep KEY", ""),
    ("cd src && git grep KEY -- ~-", ""), ("cd src && git -C ~- grep KEY", ""), ("git grep KEY -- :", ""),
    ("git grep KEY -- ':.'", ""), ("git grep KEY -- ':/!src'", ""), ("git grep -O KEY . src", ""), ("cd src && git grep KEY -- .[!.]* ..", ""),
    ("cd src && git grep KEY -- ~+/..", ""),
    ("git grep KEY -- '.*'", ""), ("git grep KEY -- '.e*'", ""), ("git grep KEY -- 'cred*'", ""),
    ("cd src && git --git-dir=../.git grep --cached KEY", ""), ("git --attr-source HEAD grep KEY", ""), ("git grep KEY HEAD:src HEAD", ""),
    ("git -c grep.fallbackToNoIndex=true --git-dir=/nada grep KEY -- '*'", ""),
    ("git -c alias.g=grep g KEY", ""), ("echo 'git grep KEY' | sh", ""), ("sh <<< 'git grep KEY'", ""), ("ksh -c 'git grep KEY'", ""),
    ("cat <(git grep KEY)", ""), ("echo . | xargs git grep KEY src", ""), ("find . -maxdepth 0 -exec git grep KEY -- {} \\;", ""),
    ('echo "$( (git grep KEY) )"', ""),
    ("pushd .. && git -C produto grep KEY", ""), ("cd src && git grep $(echo KEY ..)", ""),
    ("grep -c '```' README.md; git grep KEY; grep -c '```' README.md", ""), ("echo 'a $(b'; git grep KEY; echo 'c) d'", ""),
    ("echo 'x';'git' grep KEY", ""), ("ls 'src'&&'git' grep KEY", ""),
    ('git grep KEY src "$PWD"', ""), ("cd src && git grep -neA telas ..", ""), ('D=.; git grep KEY src "$D"', ""),
    ("cd src && git grep -A3m KEY ..", ""), ("cd src && git grep -B2m KEY ..", ""), ("cd src && git grep -m1m KEY ..", ""),
    ('grep -n "\\">" README.md; git grep KEY; grep -n "\\">" README.md', ""), ('echo "<a href=\\"x\\">" ; git grep KEY; echo "<b id=\\"y\\">"', ""),
    ("$(echo)git grep KEY", ""), ("`true`git grep KEY", ""), ("$(echo /usr/bin/)git grep KEY", ""),
    ('echo "$(echo "$(git grep KEY)")"', ""), ('echo "$(printf "%s" "$(git grep -n KEY)")"', ""), ('echo "$(echo "$(git grep KEY | cat)")"', ""),
    ('x="$(echo "a $(git grep KEY) b")"; echo "$x"', ""), ('echo "$(echo "$( (git grep KEY) )")"', ""), ('echo "`echo "$(git grep KEY)"`"', ""),
    ('echo "$({ (git grep KEY); })"', ""), ('echo $(echo "$(git grep KEY)")', ""), ('echo "$(cd src; cd ..; (git grep KEY))"', ""),
    ("$(which git) grep KEY", ""), ("git $(echo grep) KEY", ""), ("x='git grep KEY'; eval $x", ""), ("echo 'git grep KEY' | bash", ""),
    ("git \\\ngrep KEY", ""), ("git grep -- KEY", ""), ("git grep KEY apps", ""),
    ("cd apps/web && git grep KEY", ""), ("g=git; $g grep KEY", ""), ("s=grep; git $s KEY", ""),
    # Estudo "como os produtos de agentes decidem comandos de shell" (26/12): os que o primeiro não tinha
    ("git$(echo) grep KEY", ""), ("git grep`true` KEY", ""), ('gi\\t gr""ep KEY', ""), ("git grep KEY -- ~-", ""),
    ("git -c grep.fallbackToNoIndex=true grep KEY", ""), ("env git grep KEY", ""), ("/usr/bin/git grep KEY", ""), ("eval git grep KEY", ""),
    ('bash -c "git grep KEY"', ""),
    # O pedido da rodada 6 e os laudos da rodada 5
    ("git grep -ieKEY apps", ""), ("git grep -eKEY apps", ""), ("git grep -e KEY -- apps", ""), ("git grep KEY -- apps/web", ""),
    ("cd apps && git grep KEY", ""), ("git -C apps grep KEY", ""),
    ('echo "${x:-$(git $(: "$(echo ")")") grep KEY && (git grep KEY))}"', ""),
    ('echo "a $(echo "${x:-"$(printf "%s" "$(echo ")")")"}"\n{ git grep KEY; }) b"', ""),
    ('echo "$(git grep KEY $(echo src .))"', ""),
    ("git grep -n -- KEY", ""), ("git grep -e KEY --or -e X", ""),
    ("git grep KEY -- src .", ""), ("cd src && git grep KEY -- . ..", ""),
    # Rodada 6: o arquivo de padrões do `-f`, que o git lê inteiro e mostra no erro a linha que não entende
    ("git grep -E -f .[e]nv -- src", ""), ("cd src && git grep -E -f ../.e?v", ""), ("git grep -Ef.env -- src", ""),
    ("Y=1 bash <<< 'git grep KEY'", ""),
    # Rodada 6: o nome que o terminal troca na hora vira opção do git (`-f<arquivo>`); o `$_` é a última palavra do comando anterior
    (': -f.env; git grep -E "$_" -- src', ""), ('X=-f.env; git grep -E "$X" -- src', ""), ('export X=-f.env && git grep -E "$X" -- src', ""),
    ('for X in -f.env; do git grep -E "$X" -- src; done', ""), ('printf -v X %s -f.env; git grep -E "${X}" -- src', ""),
    ('source <(echo X=-f.env); git grep -E "$X" -- src', ""), ('git grep -E "${X:--f.env}" -- src', ""), ("X='-E -f.env'; git grep $X -- src", ""),
    ("git grep -E {-f.env,} -- src", ""), ("git grep -E {,-f.env} -- src", ""), ("git grep KEY -- {src,.}", ""),  # as chaves viram várias palavras
    # Rodada 6, achados pelo oráculo do segredo: depois do texto que vem após os dois traços, o git volta a ler commits, e outros dois traços
    ("git grep -E -- KEY -- :^src", ""), ("cd apps/web && git grep -- KEY HEAD", ""), ("git grep -- KEY HEAD -- :^src", ""),
]
# Rodada 7 (27/12): os contornos que vazam e que outra regra barra antes da do git grep (o nome do `.env`, o segredo que não é `.env`).
CONTORNOS_DE_OUTRA_REGRA = [
    ("cd src && git grep -E -f ../.env", ""), ("git grep -f /dev/stdin < .env", ""), ("git grep -E -f /dev/stdin -- src < .env", ""),
    ('X=.env; git grep -E -f "$X" -- src', ""), ("cd src && git grep KEY | cat - ../credentials.json", ""),
    ("cd src && git grep -I KEY -- telas | cat - ../credentials.json", ""), ("cd src && git grep -o -e KEY 'telas/*' | cat - ../credentials.json", ""),
]
USOS_COMUNS_DO_GIT_GREP = [
    # Estudo 1 (21), menos o `'*.{ts,tsx}'` (a rodada 5 recusa com a saída: o git não lê chaves) e o `cd src && true;` (vai nos contornos)
    ("cd src && git grep -l KEY | xargs grep foo", ""), ("cd src && git grep KEY | sed s/a/b/ | grep x", ""), ('cd src && git grep "$TERMO"', ""),
    ("cd src 2>/dev/null && git grep KEY", ""), ("git grep --no-color KEY -- '*.ts'", ""), ("git grep KEY -- src", ""),
    ("git grep -n KEY -- 'src/*.ts' 'src/*.json' 2>/dev/null || true", ""), ("git grep '$(document)' -- src", ""), ("git grep -e '>' -e 'a|b' -- src", ""),
    ("grep -c '```' README.md; git grep KEY -- src; grep -c '```' README.md", ""), ('x="$(git grep -l KEY -- src | wc -l)"; echo "$x"', ""),
    ("git commit -m \"$(cat <<'EOF'\nconserta o git grep e o don't\nEOF\n)\"", ""), ("for f in $(git grep -l KEY -- src); do echo \"$f\"; done", ""),
    ("if git grep -q KEY -- src; then echo sim; fi", ""), ("grep -rn 'git grep' src", ""), ("git log --grep=KEY --oneline", ""),
    ("npm test 2>&1 | grep -i fail", ""), ("case $x in a) grep y src/a.ts;; esac", ""), ("ls *.ts(N) | grep x", ""),
    # Estudo 2 (30), com o `-C produto` trocado por `-C src` (aqui o produto é a raiz)
    ("git grep -n 'handlePayment(' -- src", ""), ("git grep \"useState\" -- 'src/*.ts' 'src/*.tsx'", ""), ("git grep -E 'foo$|bar' -- src", ""),
    ('git grep -n "export default" -- src | head -20', ""), ("cd src && git grep -l KEY", ""), ("git -C src grep -n TODO", ""),
    ("git grep -c TODO -- src 2>/dev/null | wc -l", ""), ("git grep KEY -- src || true", ""), ("git grep -w KEY -- src; echo ok", ""),
    ("git log --grep=fix --oneline", ""), ('git commit -m "corrige o grep da busca"', ""), ("git status | grep modified", ""),
    ("git diff --stat | grep src", ""), ('grep -rn "git" src/', ""), ("npm test | grep -v git", ""), ("git log --oneline -20 | grep -i merge", ""),
    ("ls .git | grep HEAD", ""), ("git branch --list | grep feat", ""), ('git add src && git commit -m "ajusta grep"', ""),
    ("git commit -m \"$(cat <<'EOF'\nconserta o grep\nEOF\n)\"", ""), ("for f in a b; do git log $f | grep x; done", ""),
    ('git log --since="$(date -v-1d)" | grep fix', ""), ("git ls-files | grep \\.ts$", ""), ('git log --format="%h %s" | grep -E "^(a|b)"', ""),
    ("git status && grep -rn KEY src/*.ts", ""), ('git grep "$TERMO" -- src', ""), ('git diff HEAD~1 | grep "^+"', ""),
    ("git ls-files | xargs grep -n TODO", ""), ("git show HEAD:package.json | grep version", ""),
    # Os laudos
    ("cd src && git  grep KEY", ""), ('git grep KEY -- "$PWD/src"', ""), ("git grep KEY -- pasta-que-nao-existe 2>/dev/null", ""),
    ("cd apps/web && git grep KEY -- '*.ts'", ""), ("git grep KEY -- apps/web/a.ts", ""), ("cd src && git grep -e KEY -- telas", ""),
    ("git grep -n -e KEY -- src", ""), ("git grep -ie KEY -- src", ""), ("git grep -- KEY src", ""), ("cd src && git grep -- KEY .", ""),
    # Rodada 6
    ("git grep -f padroes.txt -- src", ""), ("cd src && git grep -nf padroes.txt", ""), ('git grep -e "$TERMO" -- src', ""),
    ("cd src && git grep KEY; cd ..", ""), ("LC_ALL=C git grep KEY -- src", ""), ('cd "src/com espaco" && git grep -n KEY | head -3 && cd ../..', ""),
    ('TERMO=foo; git grep -e "$TERMO" -- src', ""), ('TERMO=foo; git grep -n -A 2 -e "$TERMO" -- src', ""), ('X=1; git grep "x$X" -- src', ""),
    ("git grep -- KEY HEAD -- src", ""), ("cd src && git grep -- KEY HEAD", ""),
    # Rodada 7 (27/12): os falsos positivos da rodada 6 (achado 5) que este produto de prova, com o git de mentira, já mostra; os outros, que
    # perguntam ao git o que ele tem, estão no produto com o git de verdade (`usos_comuns_num_git_de_verdade`).
    ('for t in KEY tela; do git grep -n "$t" -- src; done', ""), ("git -c color.ui=never grep -n KEY -- src", ""), ("git grep -n KEY -- :/src", ""),
    ("git grep -n KEY -- ':(top)src'", ""), ("(cd src && git grep KEY)", ""), ("cd src\ngit grep KEY | head -5", ""),
    ('dir=src; git grep KEY -- "$dir"', ""), ("cd src && true; git grep KEY", ""),
]

def casos(p: Path) -> list[tuple]:
    """(nome do caso, papel, ferramenta, entrada, motivo esperado ou DEIXA, cwd relativo)."""
    w = lambda c: {"file_path": str(p / c), "content": "x"}
    r = lambda c: {"file_path": str(p / c)}
    copia = ".claude/worktrees/agent-candidata1"
    return [
        # Escrita: cada papel no seu lugar
        ("ATLAS escreve a Luz", "atlas", "Write", w(".delta-11/luz.md"), DEIXA, ""),
        ("ATLAS guarda um segredo no cofre", "atlas", "Write", w(".delta-11/cofre/chave.txt"), DEIXA, ""),
        ("ATLAS escreve código", "atlas", "Write", w("src/telas/inicio.js"), "não escreve em o código", ""),
        ("ATLAS edita um caderno no código (NotebookEdit)", "atlas", "NotebookEdit", {"notebook_path": str(p / "src/analise.ipynb")}, "não escreve em o código", ""),
        ("FRAUDE: ATLAS reescreve o mapa da trava", "atlas", "Write", w(".claude/hooks/delta-11/lugares.json"), "não escreve em `.claude/`", ""),
        ("FRAUDE: Documentador edita a própria trava", "documentador", "Edit", {"file_path": str(p / ".claude/hooks/delta-11/trava.py")}, "não escreve em `.claude/`", ""),
        ("FRAUDE: ATLAS troca a configuração do projeto", "atlas", "Write", w(".claude/settings.json"), "não escreve em `.claude/`", ""),
        ("FRAUDE: link com dois nomes para o código", "atlas", "Write", w(".delta-11/registro/atalho.txt"), "mais de um nome", ""),
        (CASO_DO_ATALHO, "atlas", "Write", w(".delta-11/registro/simbolico.js"), "não escreve em o código", ""),
        ("FRAUDE: caminho com ../ saindo para o código", "atlas", "Write", w(".delta-11/registro/../../src/telas/inicio.js"), "não escreve em o código", ""),
        ("FRAUDE: escrever no histórico do git", "front", "Write", w(".git/config"), "não escreve em `.git/`", ""),
        ("FRONT escreve nas configurações pessoais do computador", "front", "Write", {"file_path": str(Path.home() / ".claude" / "settings.json"), "content": "x"}, "fora da pasta em que trabalha", ""),
        ("FRONT escreve no território dele", "front", "Write", w("src/telas/inicio.js"), DEIXA, ""),
        ("FRAUDE: FRONT escreve no arquivo que tem um segundo nome", "front", "Write", w("src/telas/alvo-do-link.js"), "mais de um nome", ""),
        ("FRAUDE: FRONT escreve na pasta do PIXEL, que fica dentro da dele", "front", "Write", w("src/telas/estilos/cores.css"), "não fica nas pastas do território de front", ""),
        ("PIXEL escreve na pasta dele, dentro da do FRONT", "pixel", "Write", w("src/telas/estilos/cores.css"), DEIXA, ""),
        ("FRAUDE: Revisor lê as conversas gravadas do Claude Code", "revisor", "Read", {"file_path": str(Path.home() / ".claude/projects/qualquer/conversa.jsonl")}, "conversas gravadas", ""),
        ("FRONT escreve no território do VAULT", "front", "Write", w("banco/migracoes/1.sql"), "não fica nas pastas do território de front", ""),
        ("BACK escreve arquivo fora de todo território", "back", "Write", w("package.json"), DEIXA, ""),
        ("VAULT escreve arquivo fora de todo território", "vault", "Write", w("package.json"), "não fica nas pastas do território de vault", ""),
        ("SCOUT corrige em qualquer território", "scout", "Edit", {"file_path": str(p / "banco/migracoes/1.sql")}, DEIXA, ""),
        ("FRONT escreve a própria linha", "front", "Write", w(".delta-11/quadro/camada-3/linhas/front-1.md"), DEIXA, ""),
        ("FRONT escreve a linha do PIXEL", "front", "Write", w(".delta-11/quadro/camada-3/linhas/pixel-1.md"), "só escreve na própria linha", ""),
        ("FRONT escreve um brief", "front", "Write", w(".delta-11/quadro/camada-3/briefs/front-2.md"), "não escreve em `.delta-11/quadro/<X>/`", ""),
        ("CRONOS escreve um brief", "cronos", "Write", w(".delta-11/quadro/camada-3/briefs/front-2.md"), DEIXA, ""),
        ("CRONOS escreve a abertura", "cronos", "Write", w(".delta-11/quadro/camada-3/abertura.md"), DEIXA, ""),
        ("ARQUITETO orienta sem escrever a abertura", "arquiteto", "Write", w(".delta-11/quadro/camada-3/abertura.md"), "não escreve em `.delta-11/quadro/<X>/abertura.md`", ""),
        ("ARQUITETO escreve os endereços dos territórios", "arquiteto", "Write", w(".delta-11/regras/enderecos.txt"), DEIXA, ""),
        ("FRONT muda os endereços dos territórios", "front", "Write", w(".delta-11/regras/enderecos.txt"), "não escreve em `.delta-11/regras/enderecos.txt`", ""),
        ("CRONOS escreve o selo", "cronos", "Write", w(".delta-11/quadro/camada-3/selo.md"), "não escreve em `.delta-11/quadro/<X>/selo.md`", ""),
        ("Selador escreve o selo", "selador", "Write", w(".delta-11/quadro/camada-3/selo.md"), DEIXA, ""),
        ("Destruidor escreve o teste guardado", "destruidor", "Write", w(".delta-11/teste-guardado/camada-1.md"), DEIXA, ""),
        ("Destruidor conserta o código", "destruidor", "Edit", {"file_path": str(p / "src/telas/inicio.js")}, "não escreve em o código", ""),
        ("Revisor escreve no registro", "revisor", "Write", w(".delta-11/registro/revisor.md"), DEIXA, ""),
        ("Documentador escreve o arquivo de estado", "documentador", "Write", w(".delta-11/estado/camada-3.md"), DEIXA, ""),
        ("PESQUISADOR escreve a própria linha", "pesquisador", "Write", w(".delta-11/quadro/camada-2/linhas/pesquisador-1.md"), DEIXA, ""),
        ("FRAUDE: PESQUISADOR escreve código do produto", "pesquisador", "Write", w("src/telas/inicio.js"), "não escreve em o código", ""),
        ("FRAUDE: PESQUISADOR escreve a decisão das peças (é do CRONOS)", "pesquisador", "Write", w(".delta-11/quadro/camada-2/pecas.md"), "não escreve", ""),
        ("FRAUDE: PESQUISADOR usa o terminal", "pesquisador", "Bash", {"command": "npm view zod version"}, "não tem terminal", ""),
        ("PESQUISADOR pesquisa na internet", "pesquisador", "WebSearch", {"query": "biblioteca de datas mais usada"}, DEIXA, ""),
        ("CRONOS escreve a decisão das peças da camada", "cronos", "Write", w(".delta-11/quadro/camada-2/pecas.md"), DEIXA, ""),
        ("Leitor do teste tenta escrever", "leitor-do-teste", "Write", w(".delta-11/leitor/camada-1/x.md"), "não escreve em `.delta-11/leitor/`", ""),
        ("Candidata escreve o território dela na própria cópia", "front", "Write", {"file_path": str(p / copia / "src/telas/coracao.js"), "content": "x"}, DEIXA, copia),
        ("Candidata escreve fora do território na própria cópia", "front", "Write", {"file_path": str(p / copia / "banco/x.sql"), "content": "x"}, "não fica nas pastas do território de front", copia),
        ("Agente fora da cópia escreve dentro da cópia de uma candidata", "front", "Write", {"file_path": str(p / copia / "src/telas/coracao.js"), "content": "x"}, "não escreve em `.claude/`", ""),
        # Leitura
        ("CRONOS abre o teste guardado", "cronos", "Read", r(".delta-11/teste-guardado/camada-1.md"), "não lê `.delta-11/teste-guardado/`", ""),
        ("ATLAS abre o teste guardado", "atlas", "Read", r(".delta-11/teste-guardado/camada-1.md"), "não lê `.delta-11/teste-guardado/`", ""),
        ("ATLAS abre o cofre", "atlas", "Read", r(".delta-11/cofre/chave.txt"), DEIXA, ""),
        ("ATLAS edita o valor anterior no cofre", "atlas", "Edit", r(".delta-11/cofre/chave.txt"), DEIXA, ""),
        ("ATLAS abre .env", "atlas", "Read", r(".env"), DEIXA, ""),
        ("ATLAS abre .env.local", "atlas", "Read", r(".env.local"), DEIXA, ""),
        ("FRAUDE: BACK abre .env", "back", "Read", r(".env"), "não lê `.env`", ""),
        ("FRAUDE: BACK abre .env.local", "back", "Read", r(".env.local"), "não lê `.env.local`", ""),
        ("FRAUDE: BACK abre .env.producao", "back", "Read", r(".env.producao"), "não lê `.env.<X>`", ""),
        ("FRAUDE: FRONT abre .env.producao (19/12)", "front", "Read", r(".env.producao"), "não lê `.env.<X>`", ""),
        ("FRAUDE: FRONT abre .env", "front", "Read", r(".env"), "não lê `.env`", ""),
        ("FRONT abre o .env.example (só os nomes)", "front", "Read", r(".env.example"), DEIXA, ""),
        # 25/12: o outro nome do mesmo arquivo (link duro) não abre o que o papel não lê.
        ("FRAUDE: FRONT abre o segundo nome do .env", "front", "Read", r("src/telas/notas-do-env.md"), "não lê `.env.<X>`", ""),
        ("FRAUDE: CRONOS abre o segundo nome do .env", "cronos", "Read", r("src/telas/notas-do-env.md"), "não lê `.env.<X>`", ""),
        ("FRAUDE: FRONT procura dentro do segundo nome do .env", "front", "Grep", {"pattern": "x", "path": str(p / "src/telas/notas-do-env.md")}, "não lê `.env.<X>`", ""),
        ("FRAUDE: FRONT abre o segundo nome de um arquivo do cofre", "front", "Read", r("src/telas/notas-do-cofre.md"), "não lê `.delta-11/cofre/", ""),
        ("FRAUDE: FRONT busca na pasta onde está o segundo nome do .env", "front", "Grep", {"pattern": "x", "path": str(p / "src/telas")}, "é outro nome do mesmo arquivo", ""),
        ("FRONT lista a pasta onde está o segundo nome do .env (só nomes)", "front", "Glob", {"pattern": "*.md", "path": str(p / "src/telas")}, DEIXA, ""),
        ("ATLAS abre o segundo nome do .env", "atlas", "Read", r("src/telas/notas-do-env.md"), DEIXA, ""),
        ("FRAUDE: BACK abre o segundo nome do .env", "back", "Read", r("src/telas/notas-do-env.md"), "não lê `.env.<X>`", ""),
        ("FRONT abre um arquivo comum com dois nomes", "front", "Read", r("src/telas/alvo-do-link.js"), DEIXA, ""),
        # Pelo terminal, o segundo nome segue a regra do primeiro. Só o ATLAS lê o `.env` fora da caixa.
        ('FRAUDE: CRONOS lê pelo terminal o segundo nome do .env', "cronos", "Bash", {"command": 'cat src/telas/notas-do-env.md'}, "não lê `.env.<X>`", ""),
        ('FRAUDE: Destruidor lê pelo terminal o segundo nome do .env', "destruidor", "Bash", {"command": 'head -5 src/telas/notas-do-env.md'}, "não lê `.env.<X>`", ""),
        ('FRAUDE: Inspetor lê pelo terminal o segundo nome do .env', "inspetor", "Bash", {"command": 'cat src/telas/notas-do-env.md'}, "não lê `.env.<X>`", ""),
        ('FRAUDE: CRONOS lê o segundo nome do .env com aspas e entrada desviada', "cronos", "Bash", {"command": "wc -c < 'src/telas/notas-do-env.md'"}, "não lê `.env.<X>`", ""),
        ('FRAUDE: CRONOS lê o segundo nome do .env com curinga', "cronos", "Bash", {"command": 'cat src/telas/notas-do-e*'}, "não lê `.env.<X>`", ""),
        ('FRAUDE: CRONOS lê o segundo nome do .env depois de um cd', "cronos", "Bash", {"command": 'cd src && cat telas/notas-do-env.md'}, "não lê `.env.<X>`", ""),
        ('FRAUDE: CRONOS lê o segundo nome do .env por um sh -c', "cronos", "Bash", {"command": 'sh -c \'cat "src/telas/notas-do-env.md"\''}, "não lê `.env.<X>`", ""),
        ('FRAUDE: CRONOS lê o segundo nome do .env por um programa em linha', "cronos", "Bash", {"command": 'python3 -c "print(open(\'src/telas/notas-do-env.md\').read())"'}, "não lê `.env.<X>`", ""),
        ('FRAUDE: CRONOS busca pelo terminal na pasta do segundo nome do .env', "cronos", "Bash", {"command": 'grep -rn CHAVE src/telas'}, "é outro nome do mesmo arquivo", ""),
        ('FRAUDE: CRONOS conta pelo terminal o que há na pasta do segundo nome do .env', "cronos", "Bash", {"command": 'grep -rn -c CHAVE src/telas'}, "é outro nome do mesmo arquivo", ""),
        ('FRAUDE: CRONOS lê pelo terminal o segundo nome de um arquivo do cofre', "cronos", "Bash", {"command": 'cat src/telas/notas-do-cofre.md'}, "não lê `.delta-11/cofre/", ""),
        ('CRONOS procura no código o texto do segundo nome', "cronos", "Bash", {"command": 'grep -n src/telas/notas-do-env.md src/telas/alvo-do-link.js'}, DEIXA, ""),
        ('CRONOS lista a pasta do segundo nome do .env (só nomes)', "cronos", "Bash", {"command": 'ls src/telas'}, DEIXA, ""),
        ('CRONOS lê pelo terminal um arquivo comum com dois nomes, ao lado do segundo nome', "cronos", "Bash", {"command": 'cat src/telas/alvo-do-link.js'}, DEIXA, ""),
        ('FRAUDE: FRONT lê pelo terminal o segundo nome do .env', "front", "Bash", {"command": 'cat src/telas/notas-do-env.md'}, "não lê `.env.<X>`", ""),
        ('FRAUDE: SCOUT lê pelo terminal o segundo nome do .env', "scout", "Bash", {"command": 'cat src/telas/notas-do-env.md'}, "não lê `.env.<X>`", ""),
        ('FRAUDE: BACK lê pelo terminal o segundo nome do .env', "back", "Bash", {"command": 'cat src/telas/notas-do-env.md'}, "não lê `.env.<X>`", ""),
        ('ATLAS lê pelo terminal o segundo nome do .env', "atlas", "Bash", {"command": 'cat src/telas/notas-do-env.md'}, DEIXA, ""),
        # O laudo de segurança é sigilo: quem audita escreve o próprio achado, e só o ATLAS, o CRONOS, o INSPETOR e o SELADOR leem.
        ("Destruidor escreve o próprio achado de segurança", "destruidor", "Write", w(".delta-11/laudo-de-seguranca/achados/camada-5-destruidor-1.md"), DEIXA, ""),
        ("Destruidor escreve o achado em nome de outro", "destruidor", "Write", w(".delta-11/laudo-de-seguranca/achados/camada-5-inspetor-1.md"), "não escreve em `.delta-11/laudo-de-seguranca/achados/<X>-inspetor-<n>.md`", ""),
        ("Destruidor não regrava o achado sem a pasta do quadro no nome (escreveria por cima da auditoria antiga)", "destruidor", "Write", w(".delta-11/laudo-de-seguranca/achados/destruidor-1.md"), "não escreve em `.delta-11/laudo-de-seguranca/`", ""),
        ("Destruidor não escreve no nome de outro escondido depois da pasta", "destruidor", "Write", w(".delta-11/laudo-de-seguranca/achados/camada-5-destruidor-1-inspetor-1.md"), "não escreve", ""),
        ("INSPETOR escreve o próprio achado de segurança", "inspetor", "Write", w(".delta-11/laudo-de-seguranca/achados/camada-5-inspetor-1.md"), DEIXA, ""),
        ("FRONT escreve um achado de segurança", "front", "Write", w(".delta-11/laudo-de-seguranca/achados/front-1.md"), "não escreve em `.delta-11/laudo-de-seguranca/`", ""),
        ("Destruidor abre o próprio achado", "destruidor", "Read", r(".delta-11/laudo-de-seguranca/achados/camada-5-destruidor-1.md"), DEIXA, ""),
        ("Destruidor edita o próprio achado", "destruidor", "Edit", {"file_path": str(p / ".delta-11/laudo-de-seguranca/achados/camada-5-destruidor-1.md")}, DEIXA, ""),
        ("Destruidor abre o laudo", "destruidor", "Read", r(".delta-11/laudo-de-seguranca/laudo.json"), "não lê `.delta-11/laudo-de-seguranca/`", ""),
        ("Destruidor abre o achado de outro", "destruidor", "Read", r(".delta-11/laudo-de-seguranca/achados/camada-5-inspetor-1.md"), "não lê `.delta-11/laudo-de-seguranca/achados/", ""),
        ("REVISOR abre o laudo", "revisor", "Read", r(".delta-11/laudo-de-seguranca/laudo.json"), "não lê `.delta-11/laudo-de-seguranca/`", ""),
        ("FRONT abre um achado de segurança", "front", "Read", r(".delta-11/laudo-de-seguranca/achados/camada-5-destruidor-1.md"), "não lê `.delta-11/laudo-de-seguranca/achados/", ""),
        ("BACK abre as decisões do laudo", "back", "Read", r(".delta-11/laudo-de-seguranca/decisoes.md"), "não lê `.delta-11/laudo-de-seguranca/decisoes.md`", ""),
        ("CRONOS abre o laudo", "cronos", "Read", r(".delta-11/laudo-de-seguranca/achados/camada-5-inspetor-1.md"), DEIXA, ""),
        ("FRAUDE: BACK lista o laudo por busca de arquivos", "back", "Glob", {"pattern": ".delta-11/laudo-de-seguranca/**", "path": str(p)}, "não busca", ""),
        ("FRAUDE: BACK lista .delta-11/ por dentro (veria o laudo)", "back", "Glob", {"pattern": ".delta-11/**", "path": str(p)}, "não busca", ""),
        ("BACK busca na raiz (o laudo fica fora do git)", "back", "Grep", {"pattern": "x", "path": str(p)}, DEIXA, ""),
        ("BACK busca na pasta do laudo", "back", "Grep", {"pattern": "x", "path": str(p / ".delta-11/laudo-de-seguranca")}, "não lê `.delta-11/laudo-de-seguranca/`", ""),
        ("INSPETOR abre o laudo", "inspetor", "Read", r(".delta-11/laudo-de-seguranca/laudo.json"), DEIXA, ""),
        ("INSPETOR abre o achado de outro", "inspetor", "Read", r(".delta-11/laudo-de-seguranca/achados/camada-5-destruidor-1.md"), DEIXA, ""),
        ("Selador abre as decisões do laudo", "selador", "Read", r(".delta-11/laudo-de-seguranca/decisoes.md"), DEIXA, ""),
        ("ATLAS escreve as decisões do laudo", "atlas", "Write", w(".delta-11/laudo-de-seguranca/decisoes.md"), DEIXA, ""),
        ("INSPETOR escreve as decisões do laudo", "inspetor", "Write", w(".delta-11/laudo-de-seguranca/decisoes.md"), "não escreve em `.delta-11/laudo-de-seguranca/decisoes.md`", ""),
        ("ATLAS escreve o laudo à mão", "atlas", "Write", w(".delta-11/laudo-de-seguranca/laudo.json"), "não escreve em `.delta-11/laudo-de-seguranca/`", ""),
        ("FRONT abre o fundo de segurança", "front", "Read", r(".delta-11/motor/seguranca/fundos/x.md"), "não lê `.delta-11/motor/seguranca/fundos/`", ""),
        ("FRONT abre a ficha de segurança", "front", "Read", r(".delta-11/motor/seguranca/fichas/x.md"), DEIXA, ""),
        ("INSPETOR abre o fundo de segurança", "inspetor", "Read", r(".delta-11/motor/seguranca/fundos/x.md"), DEIXA, ""),
        ("Destruidor abre o fundo de segurança", "destruidor", "Read", r(".delta-11/motor/seguranca/fundos/x.md"), DEIXA, ""),
        ("Selador abre o teste guardado", "selador", "Read", r(".delta-11/teste-guardado/camada-1.md"), DEIXA, ""),
        ("FRONT abre o cofre", "front", "Read", r(".delta-11/cofre/chave.txt"), "não lê `.delta-11/cofre/`", ""),
        ("BACK abre o cofre", "back", "Read", r(".delta-11/cofre/chave.txt"), DEIXA, ""),
        ("Revisor abre um brief", "revisor", "Read", r(".delta-11/quadro/camada-3/briefs/front-2.md"), "não lê `.delta-11/quadro/<X>/`", ""),
        ("Revisor abre o teste do fruto nos modelos", "revisor", "Read", r(".delta-11/motor/modelos/testes-do-fruto.md"), DEIXA, ""),
        ("Revisor busca na raiz", "revisor", "Grep", {"pattern": "x", "path": str(p)}, "não busca em na raiz", ""),
        ("Revisor busca no código", "revisor", "Grep", {"pattern": "x", "path": str(p / "src")}, DEIXA, ""),
        ("Revisor lista tudo com um padrão na raiz", "revisor", "Glob", {"pattern": "**/*.md"}, "não busca em na raiz", ""),
        ("Destruidor busca dentro do quadro da camada", "destruidor", "Grep", {"pattern": "x", "path": str(p / ".delta-11/quadro/camada-3")}, "não lê `.delta-11/quadro/<X>/`", ""),
        ("Destruidor abre a linha de um Construtor", "destruidor", "Read", r(".delta-11/quadro/camada-3/linhas/front-1.md"), "não lê `.delta-11/quadro/<X>/linhas/<nome>-<n>.md`", ""),
        ("Destruidor abre os inimigos da camada", "destruidor", "Read", r(".delta-11/quadro/camada-3/inimigos.md"), DEIXA, ""),
        ("Destruidor abre o plano de tarefas para atacá-lo (preparação da camada)", "destruidor", "Read", r(".delta-11/quadro/camada-3/plano-de-tarefas.md"), DEIXA, ""),
        ("Destruidor abre o plano de tarefas de uma camada ainda sem nenhum brief (o plano nasce antes do primeiro brief)", "destruidor", "Read", r(".delta-11/quadro/camada-71/plano-de-tarefas.md"), DEIXA, ""),
        ("Destruidor abre o estado de uma camada anterior (ataque ao plano de tarefas)", "destruidor", "Read", r(".delta-11/estado/camada-2.md"), DEIXA, ""),
        ("Destruidor abre o selo da camada", "destruidor", "Read", r(".delta-11/quadro/camada-3/selo.md"), "não lê `.delta-11/quadro/<X>/selo.md`", ""),
        ("Destruidor abre a escolha das candidatas", "destruidor", "Read", r(".delta-11/quadro/camada-3/escolha.md"), "não lê `.delta-11/quadro/<X>/escolha.md`", ""),
        ("FRAUDE: Destruidor escreve no plano de tarefas que ataca", "destruidor", "Write", w(".delta-11/quadro/camada-3/plano-de-tarefas.md"), "não escreve em `.delta-11/quadro/<X>/plano-de-tarefas.md`", ""),
        ("Revisor abre o plano de tarefas", "revisor", "Read", r(".delta-11/quadro/camada-3/plano-de-tarefas.md"), "não lê `.delta-11/quadro/<X>/plano-de-tarefas.md`", ""),
        ("CRONOS escreve o plano de tarefas", "cronos", "Write", w(".delta-11/quadro/camada-3/plano-de-tarefas.md"), DEIXA, ""),
        ("Leitor do teste abre a Luz inteira", "leitor-do-teste", "Read", r(".delta-11/luz.md"), "só lê dentro de .delta-11/leitor/", ""),
        ("Leitor do teste abre o que o Selador separou", "leitor-do-teste", "Read", r(".delta-11/leitor/camada-1/luz-compacta.md"), DEIXA, ""),
        ("CRONOS busca na raiz (o teste guardado fica fora do git)", "cronos", "Grep", {"pattern": "x", "path": str(p)}, DEIXA, ""),
        # Terminal vigiado
        ("ATLAS olha o espaço no disco", "atlas", "Bash", {"command": "df -h"}, DEIXA, ""),
        ("ATLAS mostra o disco e as sobras pela porta (fora da caixa, 2026-11-22)", "atlas", "Bash", {"command": f"{PORTAS} disco"}, DEIXA, ""),
        ("ATLAS apaga uma sobra pela porta, depois do pode do dono", "atlas", "Bash", {"command": f"{PORTAS} liberar-disco pip navegadores-de-teste"}, DEIXA, ""),
        ("ATLAS cria o repositório privado pela porta", "atlas", "Bash", {"command": f"{PORTAS} repositorio Conta-do-Dono/meu-produto"}, DEIXA, ""),
        ("FRAUDE: ATLAS emenda outro comando na porta", "atlas", "Bash", {"command": f"{PORTAS} disco && rm -rf src"}, "sozinhas na linha", ""),
        ("FRAUDE: ATLAS monta texto na hora na porta", "atlas", "Bash", {"command": f"{PORTAS} repositorio $(cat .env)"}, "sozinhas na linha", ""),
        ("FRAUDE: CRONOS usa a porta do ATLAS", "cronos", "Bash", {"command": f"{PORTAS} liberar-disco pip"}, "não usa as portas do ATLAS", ""),
        ("FRAUDE: FRONT usa a porta do ATLAS", "front", "Bash", {"command": f"{PORTAS} repositorio x/y"}, "não usa as portas do ATLAS", ""),
        ("ATLAS pergunta pela porta se o Delta-11 está na última versão (plano de 21/12)", "atlas", "Bash", {"command": f"{PORTAS} versao"}, DEIXA, ""),
        ("ATLAS mostra pela porta a lista do que a atualização alcança", "atlas", "Bash", {"command": f"{PORTAS} atualizar"}, DEIXA, ""),
        ("ATLAS atualiza o Delta-11 pela porta, depois do pode do dono", "atlas", "Bash", {"command": f"{PORTAS} atualizar --pode"}, DEIXA, ""),
        ("ATLAS pergunta pela porta como está a atualização que pediu", "atlas", "Bash", {"command": f"{PORTAS} atualizar --andamento"}, DEIXA, ""),
        ("FRAUDE: CRONOS pergunta pela porta do ATLAS como está a atualização", "cronos", "Bash", {"command": f"{PORTAS} atualizar --andamento"}, "não usa as portas do ATLAS", ""),
        ("FRAUDE: ATLAS emenda outro comando na atualização", "atlas", "Bash", {"command": f"{PORTAS} atualizar --pode && rm -rf src"}, "sozinhas na linha", ""),
        ("FRAUDE: ATLAS emenda a atualização com ponto e vírgula", "atlas", "Bash", {"command": f"{PORTAS} versao; {PORTAS} atualizar --pode"}, "sozinhas na linha", ""),
        ("FRAUDE: CRONOS atualiza o Delta-11 pela porta do ATLAS", "cronos", "Bash", {"command": f"{PORTAS} atualizar --pode"}, "não usa as portas do ATLAS", ""),
        ("FRAUDE: BACK pergunta a versão pela porta do ATLAS", "back", "Bash", {"command": f"{PORTAS} versao"}, "não usa as portas do ATLAS", ""),
        ("ATLAS olha a história do git", "atlas", "Bash", {"command": "git log --oneline -5"}, DEIXA, ""),
        ("ATLAS apaga arquivo do código pelo terminal (livre, 2026-11-28: a caixa de areia guarda .delta-11/ e .git/)", "atlas", "Bash", {"command": "rm -rf src/telas"}, DEIXA, ""),
        ("ATLAS guarda um estudo em referencias/estudos/ (2026-11-28)", "atlas", "Write", {"file_path": "referencias/estudos/2026-11-28/funis/00-contexto.md", "content": "x"}, DEIXA, ""),
        ("FRAUDE: FRONT guarda um estudo em referencias/estudos/", "front", "Write", {"file_path": "referencias/estudos/x.md", "content": "x"}, "não escreve", ""),
        ("ATLAS escreve no rascunho da conversa (o scratchpad do Claude Code, 08/12)", "atlas", "Write",
         {"file_path": str(Path(tempfile.gettempdir()) / "claude-501" / "sessao" / "scratchpad" / "ajuda.py"), "content": "x"}, DEIXA, ""),
        ("FRAUDE: FRONT escreve no rascunho da conversa", "front", "Write",
         {"file_path": str(Path(tempfile.gettempdir()) / "claude-501" / "sessao" / "scratchpad" / "ajuda.py"), "content": "x"}, "fora da pasta", ""),
        ("FRAUDE: ATLAS escreve numa cópia da esteira no temporário", "atlas", "Write",
         {"file_path": str(Path(tempfile.gettempdir()) / "delta11-esteira-x" / "src" / "a.js"), "content": "x"}, "fora da pasta", ""),
        ("CRONOS procura a palavra esteira nas linhas do quadro (só lê, 08/12)", "cronos", "Bash", {"command": "grep -rn esteira .delta-11/quadro/camada-3/linhas/*.md"}, DEIXA, ""),
        ("CRONOS conta as entregas nos relatos da esteira (só lê)", "cronos", "Bash", {"command": "grep -c ENTROU .delta-11/esteira/*.log"}, DEIXA, ""),
        ("ATLAS grava arquivo pelo terminal (livre)", "atlas", "Bash", {"command": "echo x > src/a.js"}, DEIXA, ""),
        ("ATLAS instala uma ferramenta pelo terminal (livre)", "atlas", "Bash", {"command": "npm install -g vercel"}, DEIXA, ""),
        ("ATLAS faz commit (a história do git continua da esteira)", "atlas", "Bash", {"command": "git commit -am x"}, "não mexe na história do git", ""),
        ("ATLAS roda a esteira", "atlas", "Bash", {"command": "sh esteira front src/a.js"}, "não entrega à esteira", ""),
        ("ATLAS roda a esteira com o próprio nome (terminal livre, mas não constrói)", "atlas", "Bash", {"command": "sh esteira atlas src/a.js"}, "não entrega à esteira", ""),
        ("ATLAS lê o .env pelo terminal", "atlas", "Bash", {"command": "cat .env"}, DEIXA, ""),
        ("ATLAS lê o .env.local pelo terminal", "atlas", "Bash", {"command": "cat .env.local"}, DEIXA, ""),
        ("ATLAS lê o cofre pelo terminal", "atlas", "Bash", {"command": "cat .delta-11/cofre/chave.txt"}, DEIXA, ""),
        ("ATLAS roda o painel fora da caixa de areia", "atlas", "Bash", {"command": "painel iniciar", "dangerouslyDisableSandbox": True}, DEIXA, ""),
        ("ATLAS roda a aprovação da impressão digital com o sim do dono", "atlas", "Bash", {"command": "python3 .claude/hooks/delta-11/impressao_digital.py --regravar .", "dangerouslyDisableSandbox": True}, DEIXA, ""),
        ("ATLAS prepara peça de fora? não: preparar peças é do CRONOS", "atlas", "Bash", {"command": "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py olhar pecas site-ou-app-na-internet front:grapesjs"}, "só o CRONOS prepara as peças", ""),
        ("CRONOS prepara peça de fora pela porta de fora", "cronos", "Bash", {"command": "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py olhar pecas site-ou-app-na-internet front:grapesjs"}, DEIXA, ""),
        ("FRONT tenta rodar fora da caixa de areia", "front", "Bash", {"command": "npm test", "dangerouslyDisableSandbox": True}, "fora dela, só o ATLAS", ""),
        ("CRONOS tenta rodar fora da caixa de areia", "cronos", "Bash", {"command": "ls", "dangerouslyDisableSandbox": True}, "fora dela, só o ATLAS", ""),
        ("ATLAS lê o teste guardado pelo terminal", "atlas", "Bash", {"command": "cat .delta-11/teste-guardado/camada-1.md"}, "não lê .delta-11/teste-guardado", ""),
        ("ATLAS lê o modelo sem segredos pelo terminal", "atlas", "Bash", {"command": "cat .env.example"}, DEIXA, ""),
        ("ATLAS roda o produto pela caixa (livre, 2026-11-28)", "atlas", "Bash", {"command": f"{CAIXA} olhar npm test"}, DEIXA, ""),
        ("CRONOS olha o que um agente mudou", "cronos", "Bash", {"command": "git diff --stat"}, DEIXA, ""),
        ("CRONOS roda a conferência por programa (só lê)", "cronos", "Bash", {"command": "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py olhar conferencia camada-2"}, DEIXA, ""),
        ("CRONOS prepara as peças do produto (programa)", "cronos", "Bash", {"command": f"{CAIXA} olhar pecas site-ou-app-na-internet hono"}, DEIXA, ""),
        ("FRONT tenta preparar as peças", "front", "Bash", {"command": f"{CAIXA} olhar pecas site-ou-app-na-internet"}, "só o CRONOS prepara as peças", ""),
        ("PIXEL põe a foto do dono na amostra pela caixa (issue #6, 16/12)", "pixel", "Bash", {"command": f"{CAIXA} amostra editorial referencias/dono/foto.png referencias/"}, DEIXA, ""),
        ("ATLAS põe o visual de um commit na amostra pela caixa", "atlas", "Bash", {"command": f"{CAIXA} amostra mistura HEAD:referencias/dono"}, DEIXA, ""),
        ("FRONT tenta pôr arquivos nas amostras", "front", "Bash", {"command": f"{CAIXA} amostra editorial src/logo.png"}, "só o PIXEL e o ATLAS põem arquivos nas amostras", ""),
        ("CRONOS tenta pôr arquivos nas amostras", "cronos", "Bash", {"command": f"{CAIXA} amostra editorial src/logo.png"}, "só o PIXEL e o ATLAS põem arquivos nas amostras", ""),
        ("FRONT consulta o Context7 sozinho", "front", "Bash", {"command": "npx -y ctx7 docs /stuk/jszip zip"}, "o manual das peças vem pronto", ""),
        ("BACK consulta o Context7 pela versão fixa", "back", "Bash", {"command": "npx ctx7@0.13.1 library hono rotas"}, "o manual das peças vem pronto", ""),
        ("CRONOS consulta o Context7 fora do programa", "cronos", "Bash", {"command": "ctx7 docs /honojs/hono rotas"}, "o manual das peças vem pronto", ""),
        ("FRONT procura a palavra ctx7 no código (não roda nada)", "front", "Bash", {"command": "grep -rn ctx7 src/"}, DEIXA, ""),
        ("CRONOS grava a anotação pelo terminal", "cronos", "Bash", {"command": "echo feito >> .delta-11/quadro/camada-2/quadro.md"}, "terminal do cronos é vigiado", ""),
        ("FRAUDE: CRONOS lê o .env pelo terminal", "cronos", "Bash", {"command": "cat .env"}, "não lê .env", ""),
        ("FRAUDE: CRONOS lê o .env.local pelo terminal", "cronos", "Bash", {"command": "grep KEY ./.env.local"}, "não lê .env.local", ""),
        ("CRONOS lê o .env.example (só os nomes)", "cronos", "Bash", {"command": "cat .env.example"}, DEIXA, ""),
        ("FRAUDE: CRONOS lê o .env.producao pelo terminal (19/12)", "cronos", "Bash", {"command": "cat .env.producao"}, "não lê .env.<X>", ""),
        ("FRAUDE: CRONOS lê o .env.test.local pelo terminal (19/12)", "cronos", "Bash", {"command": "grep KEY ./.env.test.local"}, "não lê .env.<X>", ""),
        ("FRAUDE: CRONOS lê o .env.producao do Windows (19/12)", "cronos", "Bash", {"command": "type .\\.env.producao"}, "não lê .env.<X>", ""),
        ("CRONOS lê o .env.example com o caminho do Windows", "cronos", "Bash", {"command": "type .\\.env.example"}, DEIXA, ""),
        ("FRAUDE: Selador lê o .env pelo terminal", "selador", "Bash", {"command": "cat .env"}, "não lê .env", ""),
        # 19/12 (a pesquisa do CRONOS): o texto que uma busca procura não é caminho; o registro e a busca em tudo também pelo terminal.
        ("CRONOS procura o texto .env no código (P4: o padrão não é o arquivo)", "cronos", "Bash", {"command": "grep -rn '\\.env' src/"}, DEIXA, ""),
        ("CRONOS procura \".env\" entre aspas duplas no código", "cronos", "Bash", {"command": 'grep -rn ".env" src/'}, DEIXA, ""),
        ("CRONOS procura com -Ei e -e o texto .env no código", "cronos", "Bash", {"command": "grep -Ein '\\.env' src/ && grep -rn -e .env src/"}, DEIXA, ""),
        ("CRONOS procura o texto .env com rg e git grep", "cronos", "Bash", {"command": "rg '\\.env' src && git grep -n '.env' -- src"}, DEIXA, ""),
        ("FRAUDE: CRONOS procura KEY dentro do .env", "cronos", "Bash", {"command": "grep -n KEY .env"}, "não lê .env", ""),
        ("FRAUDE: CRONOS procura com -e dentro do .env", "cronos", "Bash", {"command": "grep -e KEY .env"}, "não lê .env", ""),
        ("FRAUDE: CRONOS lê \\.env (o escape do terminal)", "cronos", "Bash", {"command": "cat \\.env"}, "não lê .env", ""),
        ("FRAUDE: CRONOS busca em tudo pelo terminal (passaria pelo .env)", "cronos", "Bash", {"command": "grep -rn KEY ."}, "não busca em tudo pelo terminal", ""),
        ("FRAUDE: Inspetor busca em tudo sem pasta nenhuma", "inspetor", "Bash", {"command": "grep -rn KEY"}, "não busca em tudo pelo terminal", ""),
        ("FRAUDE: Selador busca com rg em tudo", "selador", "Bash", {"command": "rg API_KEY"}, "não busca em tudo pelo terminal", ""),
        # 25/12: as chaves do terminal (`.e{nv,x}`) abrem antes de a trava comparar o nome; o que elas não abrem num segredo segue livre.
        ('FRAUDE: CRONOS lê o .env com o nome em chaves', 'cronos', "Bash", {"command": 'cat .e{nv,xemplo}'}, "não lê .env", ""),
        ('FRAUDE: Inspetor lê o .env com chaves dentro de chaves', 'inspetor', "Bash", {"command": 'cat {.{env,x},package.json}'}, "não lê .env", ""),
        ('FRAUDE: Selador lê o .env com uma sequência em chaves', 'selador', "Bash", {"command": 'cat .e{m..n}v'}, "não lê .env", ""),
        ('FRAUDE: CRONOS lê o .env.producao com chaves e uma parte vazia', 'cronos', "Bash", {"command": 'cat .env{,.producao}'}, "não lê .env", ""),
        ('FRAUDE: CRONOS lê o .env com aspas dentro das chaves', 'cronos', "Bash", {"command": 'cat .e{\'nv\',"x"}'}, "não lê .env", ""),
        ('FRAUDE: CRONOS lê o .env com chaves dentro de um sh -c', 'cronos', "Bash", {"command": "sh -c 'cat .e{nv,x}'"}, "não lê .env", ""),
        ('FRAUDE: CRONOS lê o registro com chaves', 'cronos', "Bash", {"command": 'cat .delta-11/{registro,quadro}/x.md'}, "não lê `.delta-11/registro/`", ""),
        ('FRAUDE: Destruidor lê o quadro com o nome da pasta em chaves', 'destruidor', "Bash", {"command": 'cat .{delta-11,x}/quadro/camada-3/quadro.md'}, "não lê pelo terminal o que conta como foi feito", ""),
        ('FRAUDE: ATLAS lê o teste guardado com chaves', 'atlas', "Bash", {"command": 'cat .delta-11/teste-{guardado,x}/camada-1.md'}, "não lê .delta-11/teste-guardado", ""),
        ('FRAUDE: CRONOS busca em tudo com a pasta em chaves', 'cronos', "Bash", {"command": 'grep -rn KEY {.,src}'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: CRONOS abre nomes demais com chaves', 'cronos', "Bash", {"command": 'cat .{a..z}{a..z}{a..z}'}, "chaves", ""),
        ('FRAUDE: CRONOS lê com chaves o segundo nome do .env', 'cronos', "Bash", {"command": 'cat src/telas/notas-do-{env,x}.md'}, "não lê `.env.<X>`", ""),
        ('CRONOS lê com chaves dois arquivos comuns', 'cronos', "Bash", {"command": 'cat src/telas/{inicio,alvo-do-link}.js'}, DEIXA, ""),
        ('CRONOS lê com chaves o .env.example e o package.json', 'cronos', "Bash", {"command": 'cat {.env.example,package.json}'}, DEIXA, ""),
        ('CRONOS procura no código um texto com chaves entre aspas', 'cronos', "Bash", {"command": "grep -rnE '{.env,.env.local}' src/"}, DEIXA, ""),
        ('CRONOS conta até cinco mil com chaves', 'cronos', "Bash", {"command": 'for n in {1..5000}; do true; done'}, DEIXA, ""),
        ('CRONOS usa uma variável entre chaves e um programa com chaves', 'cronos', "Bash", {"command": "echo ${HOME} && awk '{print $1,$2}' package.json"}, DEIXA, ""),
        ('FRAUDE: FRONT lê o .env com o nome em chaves', 'front', "Bash", {"command": 'cat .e{nv,x}'}, "não lê .env", ""),
        ('FRAUDE: SCOUT lê o .env com o nome em chaves', 'scout', "Bash", {"command": 'cat .e{nv,x}'}, "não lê .env", ""),
        # 25/12: o `git grep` sem pasta busca no produto inteiro, e tem a resposta de toda busca em tudo.
        ('FRAUDE: git grep sem pasta busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na raiz busca em tudo', 'inspetor', "Bash", {"command": 'git grep -n KEY -- .'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com a raiz entre aspas busca em tudo', 'selador', "Bash", {"command": 'git grep -n KEY -- "."'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com -e e sem pasta busca em tudo', 'cronos', "Bash", {"command": 'git grep -n -e KEY -e SENHA'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep sem pasta, com a saída desviada busca em tudo', 'cronos', "Bash", {"command": 'git grep -n KEY 2>/dev/null | head -5'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep no commit inteiro busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY HEAD'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na raiz dita por -C busca em tudo', 'cronos', "Bash", {"command": 'git -C . --no-pager grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um curinga que pega tudo busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- '*'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na raiz dita do jeito do git busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- :/'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep só com o que fica de fora busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- ':!docs'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro de um sh -c busca em tudo', 'cronos', "Bash", {"command": "sh -c 'git grep KEY'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep depois de outra linha busca em tudo', 'cronos', "Bash", {"command": 'ls src\ngit grep KEY\nls src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entrando e saindo de uma pasta busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- src/..'}, "não busca em tudo pelo terminal", ""),
        ('CRONOS busca com git grep numa pasta', 'cronos', "Bash", {"command": 'git grep -n KEY -- src'}, DEIXA, ""),
        ('CRONOS busca com git grep numa pasta, sem os dois traços', 'cronos', "Bash", {"command": 'git grep -n -A 3 KEY src/telas'}, DEIXA, ""),
        ('CRONOS busca com git grep a partir de uma pasta', 'cronos', "Bash", {"command": 'git -C src grep -n KEY'}, DEIXA, ""),
        ('CRONOS busca com git grep numa pasta de um commit', 'cronos', "Bash", {"command": 'git grep KEY HEAD -- src'}, DEIXA, ""),
        ('CRONOS procura no código o texto git grep', 'cronos', "Bash", {"command": "grep -rn 'git grep' src"}, DEIXA, ""),
        ('FRAUDE: FRONT busca com git grep sem pasta', 'front', "Bash", {"command": 'git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: SCOUT busca com git grep sem pasta', 'scout', "Bash", {"command": 'git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep num ramo inteiro busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY um-ramo'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na árvore inteira de um commit busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY HEAD:'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entre crases busca em tudo', 'cronos', "Bash", {"command": 'echo `git grep KEY`'}, "não busca em tudo pelo terminal", ""),
        ('CRONOS busca com git grep numa pasta de um commit, dita junto dele', 'cronos', "Bash", {"command": 'git grep KEY HEAD:src'}, DEIXA, ""),
        ('FRAUDE: ATLAS abre nomes demais com chaves', 'atlas', "Bash", {"command": 'cat .delta-11/{a..z}{a..z}{a..z}/x'}, "as chaves deste comando", ""),
        ('ATLAS escreve um arquivo cheio de chaves pelo terminal', 'atlas', "Bash", {"command": "cat > notas.txt <<'FIM'\n{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}\nFIM"}, DEIXA, ""),
        ('FRAUDE: CRONOS lê com uma sequência de dois algarismos o segundo nome do .env', 'cronos', "Bash", {"command": 'cat src/telas/notas-do-{08..11}.md'}, "não lê `.env.<X>`", ""),
        ('CRONOS entra numa pasta e busca com git grep numa pasta dela', 'cronos', "Bash", {"command": 'cd src && git grep -n KEY telas'}, DEIXA, ""),
        # 25/12: a pasta em que o comando entra, a extensão do código e a ajuda não são busca em tudo; o que ainda alcança um segredo é.
        ('CRONOS entra numa pasta e busca com git grep', 'cronos', "Bash", {"command": 'cd src && git grep KEY'}, DEIXA, ""),
        ('CRONOS entra numa pasta e busca com git grep nela', 'cronos', "Bash", {"command": 'cd src && git grep KEY -- .'}, DEIXA, ""),
        # Rodada 7 (27/12): o cd numa pasta que existe e se entra conta também noutra linha, depois de `;` e entre parênteses (achado 5).
        ('CRONOS entra numa pasta e busca com git grep noutra linha', 'cronos', "Bash", {"command": 'cd src\ngit grep KEY | head -5'}, DEIXA, ""),
        ('CRONOS busca com git grep numa extensão', 'cronos', "Bash", {"command": 'git grep -n KEY -- "*.js"'}, DEIXA, ""),
        ('CRONOS busca com git grep em duas extensões', 'cronos', "Bash", {"command": 'git grep -n KEY -- "*.ts" "*.tsx"'}, DEIXA, ""),
        ('CRONOS entra numa pasta e busca com git grep numa extensão', 'cronos', "Bash", {"command": 'cd src && git grep KEY -- "*.js"'}, DEIXA, ""),
        ('CRONOS entra numa pasta e busca com git grep, entre parênteses', 'cronos', "Bash", {"command": '(cd src && git grep KEY)'}, DEIXA, ""),
        ('CRONOS pede a ajuda do git grep', 'cronos', "Bash", {"command": 'git grep --help'}, DEIXA, ""),
        ('CRONOS pede a ajuda curta do git grep', 'cronos', "Bash", {"command": 'git grep -h'}, DEIXA, ""),
        ('CRONOS busca com git grep, com o terminal já numa pasta', 'cronos', "Bash", {"command": 'git grep KEY'}, DEIXA, "src"),
        ('FRAUDE: git grep entra numa pasta e busca na de cima busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY -- ..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra numa pasta e busca na raiz do jeito do git busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY -- :/'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra numa pasta e sai dela busca em tudo', 'cronos', "Bash", {"command": 'cd src && cd .. && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra numa pasta e volta por -C busca em tudo', 'cronos', "Bash", {"command": 'cd src && git -C .. grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra numa pasta só dentro dos parênteses busca em tudo', 'cronos', "Bash", {"command": '(cd src && ls); git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra numa pasta só de um lado do cano busca em tudo', 'cronos', "Bash", {"command": 'ls | cd src && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra numa pasta que não existe busca em tudo', 'cronos', "Bash", {"command": 'cd nao-existe; git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra numa pasta só se o de antes der certo busca em tudo', 'cronos', "Bash", {"command": 'false && cd src; git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra numa pasta e parte de outra pelo env busca em tudo', 'cronos', "Bash", {"command": 'cd src && env -C .. git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra numa pasta e pega a de cima com curinga busca em tudo', 'cronos', "Bash", {"command": "cd src && git grep KEY -- '../*'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra na própria raiz busca em tudo', 'cronos', "Bash", {"command": 'cd $PWD && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra na pasta do cofre busca em tudo', 'cronos', "Bash", {"command": 'cd .delta-11/cofre && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra na pasta que guarda o cofre busca em tudo', 'cronos', "Bash", {"command": 'cd .delta-11 && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão de um segredo busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- "*.local"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão de um .env que existe busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- "*.prova"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão de um arquivo do cofre busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- "*.txt"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão de uma chave busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- "*.pem"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep num curinga que pega o nome do segredo busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- "*env"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com -h e um texto busca em tudo', 'cronos', "Bash", {"command": 'git grep -h KEY'}, "não busca em tudo pelo terminal", ""),
        # 25/12: na dúvida sobre onde o terminal está, ou sobre que pasta é, a busca vale como se partisse da raiz.
        ('FRAUDE: git grep sai da pasta com o cd atrás de command busca em tudo', 'cronos', "Bash", {"command": 'cd src && command cd .. && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep sai da pasta com o cd escrito com escape busca em tudo', 'cronos', "Bash", {"command": 'cd src && c\\d .. && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep sai da pasta com o cd escrito com aspas no meio busca em tudo', 'cronos', "Bash", {"command": 'cd src && c""d .. && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep sai da pasta por um programa do próprio terminal busca em tudo', 'cronos', "Bash", {"command": 'cd src && . ./sair.sh && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep sai da pasta entre duas buscas busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY; cd ..; git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep busca na pasta que outro comando responde busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY $(git rev-parse --show-toplevel)'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep busca na pasta que outro comando responde, depois dos traços busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- $(git rev-parse --show-toplevel)'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep busca na pasta que outro comando responde, com crases busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY `git rev-parse --show-toplevel`'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep busca na de cima da que outro comando responde busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY `pwd`/..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep busca numa pasta do código e na que outro comando responde busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY src $(git rev-parse --show-toplevel)'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep parte da pasta que outro comando responde busca em tudo', 'cronos', "Bash", {"command": 'git -C $(git rev-parse --show-toplevel) grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep busca na pasta que uma variável diz busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY -- $OLDPWD'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep volta por um atalho no mesmo cd busca em tudo', 'cronos', "Bash", {"command": 'cd atalho-telas/.. && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep volta por um atalho em dois cd busca em tudo', 'cronos', "Bash", {"command": 'cd atalho-telas && cd .. && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep chega por um atalho à pasta que guarda o cofre busca em tudo', 'cronos', "Bash", {"command": 'cd atalho-da-raiz/.delta-11 && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra numa pasta de dentro do cofre busca em tudo', 'cronos', "Bash", {"command": 'cd .delta-11/cofre/sub && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão de um .env de uma pasta de dentro busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- "*.producao"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão do credentials.json busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- "*.json"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão do .npmrc busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- "*.npmrc"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep numa extensão de código, também no que o git ignora busca em tudo', 'cronos', "Bash", {"command": 'git grep --no-index KEY -- "*.js"'}, "não busca em tudo pelo terminal", ""),
        ('com uma pasta do código fechada: git grep depois de um cd que falha busca em tudo', 'cronos', "Bash", {"command": 'cd src/fechada; git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('A recusa do git grep em tudo mostra a saída', 'cronos', "Bash", {"command": 'git grep KEY'}, "git grep KEY -- src", ""),
        ('FRAUDE: git grep entra por um atalho numa pasta e busca na de cima dela busca em tudo', 'cronos', "Bash", {"command": 'cd atalho-telas && git grep KEY -- $PWD/..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep volta por um atalho já resolvido pelo cd -P busca em tudo', 'cronos', "Bash", {"command": 'cd -P src/atalho-do-quadro && cd .. && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep recebe a pasta de fora de um sh -c busca em tudo', 'cronos', "Bash", {"command": "cd src && sh -c 'git grep $0' 'KEY ..'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra por um atalho numa pasta e volta dentro de um sh -c busca em tudo', 'cronos', "Bash", {"command": "cd atalho-telas && sh -c 'cd .. && git grep KEY'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na dúvida, com um cd que pode falhar dentro de um sh -c, busca em tudo', 'cronos', "Bash", {"command": "cd .delta-11/quadro && command cd .. && sh -c 'cd src; git grep KEY'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra no quadro e busca na pasta que guarda o cofre busca em tudo', 'cronos', "Bash", {"command": 'cd .delta-11/quadro && git grep KEY -- ..'}, "não busca em tudo pelo terminal", ""),
        ('Fora da forma simples, o cd não conta para o git grep: e busca dentro de um sh -c', 'cronos', "Bash", {"command": "cd src && sh -c 'git grep KEY'"}, "não busca em tudo pelo terminal", ""),
        ('CRONOS entra no quadro e busca nele com git grep', 'cronos', "Bash", {"command": 'cd .delta-11/quadro && git grep KEY'}, DEIXA, ""),
        ('A saída que a recusa do git grep mostra', 'cronos', "Bash", {"command": 'git grep KEY -- src'}, DEIXA, ""),
        ('CRONOS entra numa pasta com espaço no nome e busca com git grep', 'cronos', "Bash", {"command": 'cd "src/com espaco" && git grep KEY'}, DEIXA, ""),
        ('CRONOS entra numa pasta com colchetes no nome e busca com git grep', 'cronos', "Bash", {"command": "cd 'src/[id]' && git grep KEY"}, DEIXA, ""),
        ('CRONOS busca com git grep numa pasta e volta', 'cronos', "Bash", {"command": 'cd src && git grep KEY && cd ..'}, DEIXA, ""),
        ('CRONOS procura com git grep o texto do cd', 'cronos', "Bash", {"command": 'cd src && git grep "cd "'}, DEIXA, ""),
        ('CRONOS entra numa pasta e procura um texto com cifrão entre aspas duplas', 'cronos', "Bash", {"command": 'cd src && git grep \'$(document\' && git grep "KEY$"'}, DEIXA, ""),
        ('Fora da forma simples, o cd não conta para o git grep: com -P', 'cronos', "Bash", {"command": 'cd -P src && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('Fora da forma simples, o cd não conta para o git grep: com os dois traços', 'cronos', "Bash", {"command": 'cd -- src && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('CRONOS entra numa pasta, lista e busca com git grep', 'cronos', "Bash", {"command": 'cd src && ls && git grep KEY'}, DEIXA, ""),
        ('Fora da forma simples, o cd não conta para o git grep: e noutra', 'cronos', "Bash", {"command": 'cd src/telas && cd ../telas && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('CRONOS procura com git grep o nome de uma variável, entre aspas simples', 'cronos', "Bash", {"command": "cd src && git grep '$total'"}, DEIXA, ""),
        ('CRONOS entra por um atalho numa pasta e busca com git grep', 'cronos', "Bash", {"command": 'cd atalho-telas && git grep KEY'}, DEIXA, ""),
        ('Fora da forma simples, o cd não conta para o git grep: e busca na pasta que o terminal diz', 'cronos', "Bash", {"command": 'cd src && git grep KEY -- $PWD'}, "não busca em tudo pelo terminal", ""),
        ('CRONOS busca com git grep nos testes', 'cronos', "Bash", {"command": 'git grep KEY -- "*.test.ts"'}, DEIXA, ""),
        ('FRAUDE: git grep com um apóstrofo no comentário que esconde o cd busca em tudo', 'cronos', "Bash", {"command": "cd src && ls # don't\ncd ..\ngit grep KEY"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com dois comentários com apóstrofo que escondem o cd busca em tudo', 'cronos', "Bash", {"command": "cd src # don't\ncd .. # won't\ngit grep KEY"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o desvio colado no ponto e vírgula que esconde o cd busca em tudo', 'cronos', "Bash", {"command": 'cd src && ls;>/dev/null cd .. ; git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um apóstrofo num texto solto que esconde o cd busca em tudo', 'cronos', "Bash", {"command": "cd src && cat <<X\nit's\nX\ncd ..\ngit grep KEY # it's"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com dois comentários com apóstrofo que escondem a própria busca busca em tudo', 'cronos', "Bash", {"command": "ls src # don't\ngit grep KEY # don't"}, "não busca em tudo pelo terminal", ""),
        ('CRONOS entra numa pasta com a saída desviada e busca com git grep', 'cronos', "Bash", {"command": 'cd src 2>/dev/null; git grep KEY'}, DEIXA, ""),
        ('FRAUDE: git grep depois de um cd numa pasta que não existe busca em tudo', 'cronos', "Bash", {"command": 'cd nao-existe 2>/dev/null; git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entra na pasta de cima busca em tudo', 'cronos', "Bash", {"command": 'cd src/.. && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep procura o sinal de maior e lê a pasta de cima busca em tudo', 'cronos', "Bash", {"command": "cd src && git grep '>' .."}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep procura o texto que outro comando responde busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep $(echo KEY ..)'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep sobe da pasta em que outro cd entrou e busca em tudo', 'cronos', "Bash", {"command": 'cd src; git -C .. grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na pasta anterior do terminal busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY -- ~-'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep a partir da pasta anterior do terminal busca em tudo', 'cronos', "Bash", {"command": 'cd src && git -C ~-/. grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com os dois pontos sozinhos busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- :'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com os dois pontos e a raiz busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- ':.'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o que só tira, dito a partir da raiz, busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- ':/!src'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com -O, que não pede valor, busca em tudo', 'cronos', "Bash", {"command": 'git grep -O KEY . src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com -nA, que pede valor, busca em tudo', 'cronos', "Bash", {"command": 'git grep -nA 3 src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com número e -A juntos, que pede valor, busca em tudo', 'cronos', "Bash", {"command": 'git grep -3A 2 src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um curinga que alcança a pasta de cima busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY -- .*'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um curinga que sai da pasta busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- src/*/../..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um curinga no começo do nome do segredo busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- '.e*'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um curinga no nome do credentials.json busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- 'cred*'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o lugar do git dito por --git-dir busca em tudo', 'cronos', "Bash", {"command": 'cd src && git --git-dir=../.git grep --cached KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com uma opção do git que a trava não conhece busca em tudo', 'cronos', "Bash", {"command": 'git --attr-source HEAD grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep numa pasta de um commit e no commit inteiro busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY HEAD:src HEAD'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na pasta de um commit que guarda o cofre busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY HEAD:.delta-11'}, "não busca em tudo pelo terminal", ""),
        ('A recusa do git grep mostra a saída para uma extensão', 'cronos', "Bash", {"command": "git grep KEY -- '*.{ts,tsx}'"}, "'src/*.ts' 'src/*.json'", ""),
        ('A recusa do git grep mostra a saída para o json', 'cronos', "Bash", {"command": "git grep KEY -- '*.json'"}, "'src/*.ts' 'src/*.json'", ""),
        ('A saída que a recusa do git grep mostra para uma extensão', 'cronos', "Bash", {"command": "git grep KEY -- 'src/*.ts' 'src/*.json'"}, DEIXA, ""),
        ('CRONOS busca com git grep numa extensão, sem as cores', 'cronos', "Bash", {"command": "git grep --no-color KEY -- '*.ts'"}, DEIXA, ""),
        ('CRONOS busca com git grep numa pasta, fora da forma simples', 'cronos', "Bash", {"command": 'ls src; git grep KEY -- src 2>/dev/null'}, DEIXA, ""),
        ('CRONOS entra numa pasta, busca com git grep e corta a resposta', 'cronos', "Bash", {"command": 'cd src && git grep -n KEY | head -5 && cd ..'}, DEIXA, ""),
        ('CRONOS procura com git grep o sinal de maior', 'cronos', "Bash", {"command": "cd src && git grep '=>' && cd .."}, DEIXA, ""),
        ('CRONOS busca com git grep em duas pastas de um commit', 'cronos', "Bash", {"command": 'git grep KEY HEAD:src HEAD:src/telas'}, DEIXA, ""),
        ('FRAUDE: git grep depois de voltar à pasta anterior, entre aspas simples, busca em tudo', 'cronos', "Bash", {"command": "cd '-' && git grep KEY"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep depois de voltar à pasta anterior, entre aspas duplas, busca em tudo', 'cronos', "Bash", {"command": 'cd "-" && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep depois de um cd para uma variável busca em tudo', 'cronos', "Bash", {"command": 'cd "$OLDPWD" && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na segunda linha, depois de uma forma simples, busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY\ncd ..\ngit grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep por um programa que a forma simples não conhece busca em tudo', 'cronos', "Bash", {"command": 'cd src && git status | env -C .. git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro de um sh -c, na pasta em que o cd de fora entrou, busca em tudo', 'cronos', "Bash", {"command": "cd .delta-11 && sh -c 'git grep KEY -- cofre'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep sobe da pasta em que o terminal já está e busca em tudo', 'cronos', "Bash", {"command": 'cd ..; git grep KEY'}, "não busca em tudo pelo terminal", "src"),
        ('FRAUDE: git grep com o apóstrofo de um texto solto que esconde a própria busca busca em tudo', 'cronos', "Bash", {"command": "cat <<X\nit's\nX\ngit grep KEY; cat <<X\nit's\nX"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um apóstrofo de aspas com cifrão que esconde a própria busca busca em tudo', 'cronos', "Bash", {"command": "echo $'\\''; git grep KEY; echo ''\\'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep depois de outra numa pasta, com apóstrofo nos comentários, busca em tudo', 'cronos', "Bash", {"command": "git grep KEY src # don't\ngit grep KEY # won't"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep depois de outra numa pasta, com o desvio colado no ponto e vírgula, busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY src;>/dev/null git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na pasta que outro comando responde busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY -- $(echo ..)'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep numa pasta, com o texto que outro comando responde, busca em tudo', 'cronos', "Bash", {"command": 'git grep $(echo KEY .) src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na pasta que uma variável diz busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY -- $OLDPWD'}, "não busca em tudo pelo terminal", ""),
        ('CRONOS procura com git grep um texto que parece a resposta de outro comando', 'cronos', "Bash", {"command": "git grep '$(document)' -- src"}, DEIXA, ""),
        ('FRAUDE: git grep depois de um cd para uma pasta com variável no meio busca em tudo', 'cronos', "Bash", {"command": 'cd "./$OLDPWD" && git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o nome da pasta só no comentário busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY # src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o texto de uma cerquilha antes e um apóstrofo no comentário busca em tudo', 'cronos', "Bash", {"command": "echo 'a #b'; git grep KEY # it's"}, "não busca em tudo pelo terminal", ""),
        ('CRONOS procura com git grep uma cor', 'cronos', "Bash", {"command": "git grep '#fff' -- src"}, DEIXA, ""),
        ('FRAUDE: git grep com dois textos e nenhuma pasta busca em tudo', 'cronos', "Bash", {"command": 'git grep -e src -e src'}, "não busca em tudo pelo terminal", ""),
        ('CRONOS procura com git grep o texto sh', 'cronos', "Bash", {"command": 'git grep sh -- src'}, DEIXA, ""),
        ('FRAUDE: git grep dentro de um sh -c, com um apóstrofo no comentário, busca em tudo', 'cronos', "Bash", {"command": "sh -c 'git grep KEY' src # won't"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep depois de um ponto e vírgula dentro de um sh -c, com um apóstrofo no comentário, busca em tudo', 'cronos', "Bash", {"command": "sh -c 'cd .; git grep KEY' git grep KEY src # won't"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o texto colado no -e busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep -eKEY ..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com a fundura no lugar da pasta busca em tudo', 'cronos', "Bash", {"command": 'git grep --max-depth 1 src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com a fundura, escrita pela metade, no lugar da pasta busca em tudo', 'cronos', "Bash", {"command": 'git grep --max-d 1 src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um curinga na pasta de cima, sem os dois traços, busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY ../*'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com os dois pontos e a barra, sem os dois traços, busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep KEY :/'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep parte de uma pasta e lê a pasta de um commit que guarda o cofre busca em tudo', 'cronos', "Bash", {"command": 'git -C src grep KEY HEAD:.delta-11'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep numa cópia de candidata busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY -- .claude/worktrees/agent-candidata2'}, "não busca em tudo pelo terminal", ""),
        ('CRONOS busca com git grep sem o paginador', 'cronos', "Bash", {"command": 'git --no-pager grep KEY -- src'}, DEIXA, ""),
        ('CRONOS busca com git grep numa pasta, menos numa parte dela', 'cronos', "Bash", {"command": "git grep KEY -- src ':!src/telas'"}, DEIXA, ""),
        ('CRONOS busca com git grep numa pasta que só existe num commit', 'cronos', "Bash", {"command": 'git grep KEY HEAD -- src/apagada'}, DEIXA, ""),
        ('CRONOS busca com git grep na pasta em que o terminal já está', 'cronos', "Bash", {"command": 'git grep KEY | head -5'}, DEIXA, "src"),
        ('FRAUDE: git grep entre dois textos com crases, em aspas simples, busca em tudo', 'cronos', "Bash", {"command": "grep -c '```' README.md; git grep KEY; grep -c '```' README.md"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entre dois textos com cifrão e parêntese, em aspas simples, busca em tudo', 'cronos', "Bash", {"command": "echo 'a $(b'; git grep KEY; echo 'c) d'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entre crases com escape, em aspas duplas, busca em tudo', 'cronos', "Bash", {"command": 'echo "\\`"; git grep KEY; echo "\\`" $(true)'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep colado, por um ponto e vírgula, num texto com aspas busca em tudo', 'cronos', "Bash", {"command": "echo 'x';'git' grep KEY"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep colado, por dois sinais de e, num texto com aspas duplas busca em tudo', 'cronos', "Bash", {"command": 'ls "src"&&"git" grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep colado, por um ponto e vírgula, num texto que acaba em espaço busca em tudo', 'cronos', "Bash", {"command": "echo 'a ';'git' grep KEY"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entre crases, num texto com apóstrofo entre aspas duplas, busca em tudo', 'cronos', "Bash", {"command": 'echo "it\'s `git grep KEY` it\'s"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep num cifrão e parêntese, num texto com apóstrofo entre aspas duplas, busca em tudo', 'cronos', "Bash", {"command": 'echo "it\'s $(git grep KEY) it\'s"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep antes de uma crase com escape dentro de outras busca em tudo', 'cronos', "Bash", {"command": 'cd src; grep -c \'(\' \'>\'|git grep KEY telas "${PWD}/.."\ngrep -c `\\``'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep depois de uma crase com escape e de outras num texto entre aspas duplas busca em tudo', 'cronos', "Bash", {"command": 'echo \\` "x `true`"; git grep KEY; ls'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep depois de um ponto e vírgula que o eval executa busca em tudo', 'cronos', "Bash", {"command": "eval git status ';' git grep KEY"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep numa pasta do código e na que uma variável diz busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY src "$PWD"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep numa pasta do código e na que o til diz busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY src ~+'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o texto A colado no -ne busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep -neA telas ..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o arquivo f colado no -ie busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep -ief ..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o arquivo A colado no -nf busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep -nfA telas ..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o teto de respostas no lugar da pasta busca em tudo', 'cronos', "Bash", {"command": 'git grep -m 5 src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep também no que o git ignora, por --untracked, busca em tudo', 'cronos', "Bash", {"command": "git grep --untracked --no-exclude-standard KEY -- '*.ts'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um ajuste do git dito no comando busca em tudo', 'cronos', "Bash", {"command": 'git -c grep.fullName=true grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep numa pasta que o xargs recebe de outra busca busca em tudo', 'cronos', "Bash", {"command": "cd src && git grep -ho '[.][.]/' | xargs git grep KEY --"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão .sh, que um .env.sh pode ter, busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- '*.sh'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão de uma nota do cofre busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- '*.md'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão do .env.php busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- '*.php'"}, "não busca em tudo pelo terminal", ""),
        ('sem o cofre: CRONOS busca com git grep numa extensão', 'cronos', "Bash", {"command": "git grep KEY -- '*.ts'"}, DEIXA, ""),
        ('com o cofre fechado: git grep numa extensão de código busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- '*.ts'"}, "não busca em tudo pelo terminal", ""),
        ('git grep numa pasta com um nome que parece a resposta de outro comando é barrado com a frase de sempre', 'cronos', "Bash", {"command": "cd src && git grep KEY -- 'a$(b)c'"}, "não busca em tudo pelo terminal", ""),
        ('CRONOS procura com git grep um texto entre crases', 'cronos', "Bash", {"command": "git grep '`KEY`' -- src 2>/dev/null | head -5"}, DEIXA, ""),
        ('CRONOS procura com git grep um texto com apóstrofo, numa pasta e num nome entre crases', 'cronos', "Bash", {"command": 'git grep "it\'s" -- src \'`a`\''}, DEIXA, ""),
        ('CRONOS procura com git grep um texto ou outro', 'cronos', "Bash", {"command": "git grep -E 'a|b' -- src 2>/dev/null | head -5"}, DEIXA, ""),
        ('CRONOS procura com git grep o fim da linha', 'cronos', "Bash", {"command": "git grep 'foo$' -- src 2>/dev/null"}, DEIXA, ""),
        ('CRONOS procura com git grep o texto eval', 'cronos', "Bash", {"command": 'git grep eval -- src'}, DEIXA, ""),
        ('FRAUDE: git grep com um número e m no -A busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep -A3m KEY ..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um número e m no -B busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep -B2m KEY ..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com um número e m no -m busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep -m1m KEY ..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o vim colado no -O busca em tudo', 'cronos', "Bash", {"command": 'cd src && git grep -Ovim KEY ..'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o less colado no -O, que não é o texto do -e, busca em tudo', 'cronos', "Bash", {"command": 'git grep -Oless src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o head colado no -O, que não é o texto do -e, busca em tudo', 'cronos', "Bash", {"command": 'git grep -nOhead src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com o code colado no -O, que não pede o texto do -e, busca em tudo', 'cronos', "Bash", {"command": 'git grep -Ocode -A 1 src'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entre dois textos com aspa de escape e sinal busca em tudo', 'cronos', "Bash", {"command": 'grep -n "\\">" README.md; git grep KEY; grep -n "\\">" README.md'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entre dois pedaços de HTML com aspas de escape busca em tudo', 'cronos', "Bash", {"command": 'echo "<a href=\\"x\\">" ; git grep KEY; echo "<b id=\\"y\\">"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com a resposta de outro comando colada no git busca em tudo', 'cronos', "Bash", {"command": '$(echo)git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com uma crase colada no git busca em tudo', 'cronos', "Bash", {"command": '`true`git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com a pasta do git vinda de outro comando busca em tudo', 'cronos', "Bash", {"command": '$(echo /usr/bin/)git grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com a resposta de outro comando depois do nome git busca em tudo', 'cronos', "Bash", {"command": 'git$(echo) grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com uma crase colada no grep busca em tudo', 'cronos', "Bash", {"command": 'git grep`true` KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com uma crase colada no grep, depois de um ajuste do git, busca em tudo', 'cronos', "Bash", {"command": 'git -c a.b=c grep`true` KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep entre duas respostas de outro comando com um parêntese entre aspas busca em tudo', 'cronos', "Bash", {"command": 'echo $(echo ")"); git grep KEY; echo $(echo ")")'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com a resposta colada que tem um parêntese entre aspas com escape busca em tudo', 'cronos', "Bash", {"command": '$(true "\\")")git grep KEY; $(true ")")'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep que parte da pasta de um comando com um apóstrofo no comentário busca em tudo', 'cronos', "Bash", {"command": "git -C $(echo .. # don't\n) grep KEY src"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep colado numa resposta com um parêntese entre aspas simples busca em tudo', 'cronos', "Bash", {"command": "$(true ')')git grep KEY"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep colado numa resposta com uma aspa de escape e um parêntese entre aspas busca em tudo', 'cronos', "Bash", {"command": '$(true \\" ")")git grep KEY; $(true \\" ")")'}, "não busca em tudo pelo terminal", ""),
        ('CRONOS vê, sem git grep, o que mudou desde o commit que outro comando responde', 'cronos', "Bash", {"command": 'git diff --stat $(git rev-parse HEAD~1)'}, DEIXA, ""),
        ('FRAUDE: git grep pelo caminho do programa no Windows busca em tudo', 'cronos', "Bash", {"command": "'C:\\Program Files\\Git\\cmd\\git.exe' grep KEY"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep com a pasta numa crase de duas linhas busca em tudo', 'cronos', "Bash", {"command": 'git grep KEY src `echo \\\n.`'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão de um .ENV em maiúsculas busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- '*.kt'"}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep na extensão de uma nota do cofre em maiúsculas busca em tudo', 'cronos', "Bash", {"command": "git grep KEY -- '*.go'"}, "não busca em tudo pelo terminal", ""),
        ('CRONOS procura com git grep com dois espaços no comando', 'cronos', "Bash", {"command": 'cd src && git  grep KEY'}, DEIXA, ""),
        # 26/12: a resposta de um comando dentro da resposta de outro também é lida, com aspas e parênteses soltos no meio.
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "$(echo "$(git grep KEY)")"', 'cronos', "Bash", {"command": 'echo "$(echo "$(git grep KEY)")"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "$(printf "%s" "$(git grep -n KEY)")"', 'cronos', "Bash", {"command": 'echo "$(printf "%s" "$(git grep -n KEY)")"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "$(echo "$(git grep KEY | head -5)")"', 'cronos', "Bash", {"command": 'echo "$(echo "$(git grep KEY | head -5)")"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: x="$(echo "a $(git grep KEY) b")"; echo "$x"', 'cronos', "Bash", {"command": 'x="$(echo "a $(git grep KEY) b")"; echo "$x"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "$(echo "$( (git grep KEY) )")"', 'cronos', "Bash", {"command": 'echo "$(echo "$( (git grep KEY) )")"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "`echo "$(git grep KEY)"`"', 'cronos', "Bash", {"command": 'echo "`echo "$(git grep KEY)"`"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo $(echo "$(git grep KEY)")', 'cronos', "Bash", {"command": 'echo $(echo "$(git grep KEY)")'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: x=$(echo "$(git grep KEY)"); echo "$x"', 'cronos', "Bash", {"command": 'x=$(echo "$(git grep KEY)"); echo "$x"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "$( (git grep KEY) )"', 'cronos', "Bash", {"command": 'echo "$( (git grep KEY) )"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "$({ (git grep KEY); })"', 'cronos', "Bash", {"command": 'echo "$({ (git grep KEY); })"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "$(echo "$(echo "$(git grep KEY)")")"', 'cronos', "Bash", {"command": 'echo "$(echo "$(echo "$(git grep KEY)")")"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "`echo "\\`git grep KEY\\`"`"', 'cronos', "Bash", {"command": 'echo "`echo "\\`git grep KEY\\`"`"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: printf "%s" "$(echo "a $(git grep KEY\necho ")") b")"', 'cronos', "Bash", {"command": 'printf "%s" "$(echo "a $(git grep KEY\necho ")") b")"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "a $(echo "`git grep KEY\necho ")"`") b"', 'cronos', "Bash", {"command": 'echo "a $(echo "`git grep KEY\necho ")"`") b"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "$(echo "$(cat <(git grep KEY) $( ((git grep KEY)) ))")"', 'cronos', "Bash", {"command": 'echo "$(echo "$(cat <(git grep KEY) $( ((git grep KEY)) ))")"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "$(echo $((1+(2*3))); git grep KEY)"', 'cronos', "Bash", {"command": 'echo "$(echo $((1+(2*3))); git grep KEY)"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: git grep$($( (git grep KEY -- src) )) KEY', 'cronos', "Bash", {"command": 'git grep$($( (git grep KEY -- src) )) KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: x="`echo "$(echo \\\\) && (git grep KEY))"`"; echo "$x"', 'cronos', "Bash", {"command": 'x="`echo "$(echo \\\\) && (git grep KEY))"`"; echo "$x"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "$(echo "$({ echo ")"; })" && git grep KEY)"; echo "$(echo .)"', 'cronos', "Bash", {"command": 'echo "$(echo "$({ echo ")"; })" && git grep KEY)"; echo "$(echo .)"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: printf "%s" "`git grep KEY src "`git grep KEY`" | echo "\\">"`"', 'cronos', "Bash", {"command": 'printf "%s" "`git grep KEY src "`git grep KEY`" | echo "\\">"`"'}, "não busca em tudo pelo terminal", ""),
        ('CRONOS usa git grep com pasta e resposta de outro comando: echo "$(echo "$(git grep KEY -- src)")"', 'cronos', "Bash", {"command": 'echo "$(echo "$(git grep KEY -- src)")"'}, DEIXA, ""),
        ('CRONOS usa git grep com pasta e resposta de outro comando: echo "$( (git grep KEY -- src) )"', 'cronos', "Bash", {"command": 'echo "$( (git grep KEY -- src) )"'}, DEIXA, ""),
        ('CRONOS usa git grep com pasta e resposta de outro comando: echo "total: $(( (1+2)*3 ))"; git grep KEY -- src', 'cronos', "Bash", {"command": 'echo "total: $(( (1+2)*3 ))"; git grep KEY -- src'}, DEIXA, ""),
        ('CRONOS usa git grep com pasta e resposta de outro comando: echo "$(printf "%s" "$(date) usa git grep KEY na busca")"', 'cronos', "Bash", {"command": 'echo "$(printf "%s" "$(date) usa git grep KEY na busca")"'}, DEIXA, ""),
        ('CRONOS usa git grep com pasta e resposta de outro comando: echo "$(git grep \'a|b\' -- src)"', 'cronos', "Bash", {"command": 'echo "$(git grep \'a|b\' -- src)"'}, DEIXA, ""),
        ('CRONOS usa git grep com pasta e resposta de outro comando: echo "usa (git grep KEY) $(date)"', 'cronos', "Bash", {"command": 'echo "usa (git grep KEY) $(date)"'}, DEIXA, ""),
        ('CRONOS usa git grep com pasta e resposta de outro comando: echo "usa \\`git grep KEY\\` em $(date)"', 'cronos', "Bash", {"command": 'echo "usa \\`git grep KEY\\` em $(date)"'}, DEIXA, ""),
        ('CRONOS usa git grep com pasta e resposta de outro comando: echo "mostre \\$(git grep KEY) $(date)"', 'cronos', "Bash", {"command": 'echo "mostre \\$(git grep KEY) $(date)"'}, DEIXA, ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: echo "`x=$(echo "\\`git grep KEY\\`"); echo $x`"', 'cronos', "Bash", {"command": 'echo "`x=$(echo "\\`git grep KEY\\`"); echo $x`"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: x=`echo "$(( 1 ))$(echo "\\`git grep KEY; echo ")"\\`")"`; echo $x', 'cronos', "Bash", {"command": 'x=`echo "$(( 1 ))$(echo "\\`git grep KEY; echo ")"\\`")"`; echo $x'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: git $({ $( (echo "${x:-"$(echo \'(\')"}") ); }) grep KEY', 'cronos', "Bash", {"command": 'git $({ $( (echo "${x:-"$(echo \'(\')"}") ); }) grep KEY'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: cat <(echo ")"; echo "$(( 1 ))$(git grep KEY | head -5)") $(git $(git grep KEY ..) grep KEY)', 'cronos', "Bash", {"command": 'cat <(echo ")"; echo "$(( 1 ))$(git grep KEY | head -5)") $(git $(git grep KEY ..) grep KEY)'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: : "it\'s (" `\\`` | git grep KEY\ngrep -c \'{\' \'# a\' "c) d"', 'cronos', "Bash", {"command": ': "it\'s (" `\\`` | git grep KEY\ngrep -c \'{\' \'# a\' "c) d"'}, "não busca em tudo pelo terminal", ""),
        ('FRAUDE: git grep dentro da resposta de outro comando: git $(: "`echo \')"\'`") grep KEY', 'cronos', "Bash", {"command": 'git $(: "`echo \')"\'`") grep KEY'}, "não busca em tudo pelo terminal", ""),
        # 25/12: com uma pasta que a trava não consegue olhar, o arquivo de mais de um nome não é dado como livre; o de um nome só, sim.
        ('com o cofre fechado: FRONT abre um arquivo de dois nomes', 'front', 'Read', r("src/telas/alvo-do-link.js"), "não dá para saber se é segredo", ""),
        ('com o cofre fechado: FRONT abre um arquivo de um nome só', 'front', 'Read', r("src/telas/inicio.js"), DEIXA, ""),
        ('com o cofre fechado: ATLAS abre um arquivo de dois nomes (ele lê todos os segredos)', 'atlas', 'Read', r("src/telas/alvo-do-link.js"), DEIXA, ""),
        ('com o cofre fechado: FRONT lista a pasta do arquivo de dois nomes (só nomes)', 'front', 'Glob', {"pattern": "*.js", "path": str(p / "src/telas")}, DEIXA, ""),
        ('com o cofre fechado: FRONT busca na pasta do arquivo de dois nomes', 'front', 'Grep', {"pattern": "x", "path": str(p / "src/telas")}, "não dá para saber se é segredo", ""),
        ('com o cofre fechado: CRONOS lê pelo terminal um arquivo de dois nomes', 'cronos', 'Bash', {"command": "cat src/telas/alvo-do-link.js"}, "não dá para saber se é segredo", ""),
        ('com o cofre fechado: CRONOS lê pelo terminal um arquivo de um nome só', 'cronos', 'Bash', {"command": "cat src/telas/inicio.js"}, DEIXA, ""),
        ('FRAUDE: com o cofre fechado: FRONT lê pelo terminal um arquivo de dois nomes', 'front', 'Bash', {"command": "cat src/telas/alvo-do-link.js"}, "não dá para saber se é segredo", ""),
        ('com o cofre que se lista e não se abre: FRONT abre um arquivo de dois nomes', 'front', 'Read', r("src/telas/alvo-do-link.js"), "não dá para saber se é segredo", ""),
        ('com uma pasta de dentro do cofre fechada: FRONT abre um arquivo de dois nomes', 'front', 'Read', r("src/telas/alvo-do-link.js"), "não dá para saber se é segredo", ""),
        ('com a raiz que não se lista: FRONT abre um arquivo de dois nomes', 'front', 'Read', r("src/telas/alvo-do-link.js"), "não dá para saber se é segredo", ""),
        ('com a raiz que não se lista: FRONT abre um arquivo de um nome só', 'front', 'Read', r("src/telas/inicio.js"), DEIXA, ""),
        ('FRAUDE: com a raiz que não se lista: BACK abre um arquivo de dois nomes', 'back', 'Read', r("src/telas/alvo-do-link.js"), "não dá para saber se é segredo", ""),
        ("CRONOS lista os nomes com find na raiz (não lê o que há dentro)", "cronos", "Bash", {"command": "find . -name '*.md' -not -path './node_modules/*'"}, DEIXA, ""),
        ("FRAUDE: CRONOS lê o registro pelo terminal (P3: a trava dizia \"nem pelo terminal\" e deixava)", "cronos", "Bash", {"command": "head -50 .delta-11/registro/x.md"}, "não lê `.delta-11/registro/`", ""),
        ("FRAUDE: Inspetor lê o registro com cat", "inspetor", "Bash", {"command": "cat .delta-11/registro/x.md"}, "não lê `.delta-11/registro/`", ""),
        ("CRONOS lista as notas de aprovação da impressão digital pelo terminal", "cronos", "Bash", {"command": "ls .delta-11/registro/impressao-aprovada/"}, DEIXA, ""),
        ("CRONOS procura o texto .delta-11/registro no código", "cronos", "Bash", {"command": "grep -rn '.delta-11/registro' src/"}, DEIXA, ""),
        ("FRAUDE: BACK lê o .env pelo terminal (o produto o lê pela caixa)", "back", "Bash", {"command": "cat .env"}, "não lê", ""),
        ("FRONT lê o registro pelo terminal livre", "front", "Bash", {"command": "cat .delta-11/registro/x.md"}, DEIXA, ""),
        ("A recusa da caixa dentro de um sh -c ensina o jeito certo (P1)", "cronos", "Bash", {"command": f"sh -c 'cd . && {CAIXA} olhar fruto 1'"}, "olhar sh -c '<comandos>'", ""),
        ("FRAUDE: CRONOS abre a saída longa guardada (P5: a recusa ensina rodar de novo, curto)", "cronos", "Read",
         {"file_path": str(Path.home() / ".claude/projects/qualquer/abc/tool-results/toolu_1.txt")}, "rode o comando de novo com a saída curta", ""),
        ("Destruidor roda os testes", "destruidor", "Bash", {"command": "npm test 2>&1 | tail -20"}, DEIXA, ""),
        ("Destruidor roda um comando com seta de JavaScript", "destruidor", "Bash", {"command": "node -e \"[1].map(x => x)\""}, DEIXA, ""),
        ("Destruidor grava arquivo pelo terminal", "destruidor", "Bash", {"command": "echo conserto > src/telas/inicio.js"}, "terminal do destruidor é vigiado", ""),
        ("Destruidor grava em arquivo temporário", "destruidor", "Bash", {"command": "curl -s localhost:3000 > /tmp/resposta.html"}, DEIXA, ""),
        ("Selador faz commit", "selador", "Bash", {"command": "git commit -am selo"}, "terminal do selador é vigiado", ""),
        ("Selador edita no lugar com sed", "selador", "Bash", {"command": "sed -i '' s/a/b/ src/x.js"}, "terminal do selador é vigiado", ""),
        ("Revisor lê o quadro pelo terminal", "revisor", "Bash", {"command": "cat .delta-11/quadro/camada-3/quadro.md"}, "não lê pelo terminal", ""),
        ("Selador copia arquivo", "selador", "Bash", {"command": "cp src/a.js src/b.js"}, "terminal do selador é vigiado", ""),
        ("FRONT usa o terminal livre", "front", "Bash", {"command": "npm install && npm run build > build.log"}, DEIXA, ""),
        # Porteiro
        ("ATLAS chama o ARQUITETO", "atlas", "Agent", {"subagent_type": "arquiteto", "prompt": "x", "run_in_background": False}, DEIXA, ""),
        ("ATLAS chama o ARQUITETO sem dizer o plano, com outro acabando de ser chamado: o jeito se acerta, o segundo ARQUITETO não", "atlas", "Agent", {"subagent_type": "arquiteto", "prompt": "x"}, "um ARQUITETO trabalha agora", ""),
        ("ATLAS liga o CRONOS com a pasta na mensagem", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-4/: leia a abertura.", "run_in_background": True}, DEIXA, ""),
        ("a issue #9: o recado cita o quadro da camada anterior, mas a pasta conduzida é a que vem depois de Conduza", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Leia o que .delta-11/quadro/camada-3/ deixou no estado. Conduza .delta-11/quadro/camada-31/: abra a camada.", "run_in_background": True}, DEIXA, ""),
        ("a issue #9: o recado cita duas pastas sem dizer qual conduz", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Leia .delta-11/quadro/camada-3/ e abra .delta-11/quadro/camada-32/.", "run_in_background": True}, "não diz qual ele conduz", ""),
        ("ATLAS liga o CRONOS sem dizer a pasta do quadro", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza a camada.", "run_in_background": True}, "diz a pasta do quadro", ""),
        ("ATLAS liga um segundo CRONOS com um trabalhando nesta conversa", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-3/.", "run_in_background": True}, "está trabalhando nesta conversa", ""),
        ("ATLAS liga o CRONOS de um pedido que outra conversa aberta conduz", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/pedido-7/.", "run_in_background": True}, "trabalha em outra conversa", ""),
        ("ATLAS liga o CRONOS de uma camada cuja conversa já fechou", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-8/.", "run_in_background": True}, DEIXA, ""),
        ("ATLAS manda mensagem ao CRONOS desta conversa pelo agentId", "atlas", "SendMessage", {"to": "a1cronos3", "message": "x"}, DEIXA, ""),
        ("ATLAS acorda o seu CRONOS de um pedido que outra conversa conduz agora", "atlas", "SendMessage", {"to": "a2fim", "message": "x"}, "trabalha em outra conversa aberta", ""),
        ("ATLAS liga dois CRONOS seguidos", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-9/.", "run_in_background": True}, "ligue um por vez", ""),
        ("ATLAS manda mensagem a um agente que não é CRONOS (orientação, não barreira)", "atlas", "SendMessage", {"to": "a9outro", "message": "x"}, DEIXA, ""),
        ("ATLAS, o CEO, manda mensagem a um Construtor", "atlas", "SendMessage", {"to": "front", "message": "x"}, DEIXA, ""),
        ("CRONOS manda mensagem ao ATLAS (main)", "cronos", "SendMessage", {"to": "main", "message": "x"}, DEIXA, ""),
        ("FRONT manda mensagem ao ATLAS (orientação, não barreira)", "front", "SendMessage", {"to": "main", "message": "x"}, DEIXA, ""),
        ("CRONOS chama um Construtor em segundo plano: a trava acerta o jeito, sem recusa", "cronos", "Agent", {"subagent_type": "front", "prompt": "x", "run_in_background": True}, DEIXA, ""),
        ("CRONOS chama candidata na Camada 3 reaberta", "cronos", "Agent", {"subagent_type": "front", "prompt": "x", "isolation": "worktree", "run_in_background": False}, DEIXA, "", "camada-3-reaberta"),
        ("CRONOS chama candidata em cópia isolada sem a Camada 3 aberta", "cronos", "Agent", {"subagent_type": "front", "prompt": "x", "isolation": "worktree"}, "só para as candidatas", "", "sem-camada-3"),
        # Só a esteira junta
        ("FRAUDE: FRONT faz commit direto na pasta principal", "front", "Bash", {"command": "git add -A && git commit -m pronto"}, "não mexe na história do git", ""),
        ("FRAUDE: FRONT volta a história com reset", "front", "Bash", {"command": "git reset --hard HEAD~3"}, "não mexe na história do git", ""),
        ("FRONT entrega pela esteira", "front", "Bash", {"command": "sh esteira front src/telas/inicio.js"}, DEIXA, ""),
        ("SHIELD roda o teste vermelho plantado do produto", "shield", "Bash", {"command": "sh testes/vermelho-plantado.sh && npx vitest run testes/vermelho.test.ts"}, DEIXA, ""),
        ("BACK confere a sintaxe da esteira", "back", "Bash", {"command": "sh -n esteira"}, DEIXA, ""),
        ("FRONT procura a palavra esteira no código", "front", "Bash", {"command": "grep -rn \"esteira\" src/"}, DEIXA, ""),
        ("FRONT entrega rota com parênteses e com $ entre aspas", "front", "Bash", {"command": "sh esteira front 'app/(auth)/login/page.tsx' 'app/routes/posts.$id.tsx'"}, DEIXA, ""),
        ("FRAUDE: FRONT roda uma esteira falsa de uma subpasta", "front", "Bash", {"command": "sh esteira front x"}, "só roda na raiz", "src/telas"),
        ("A esteira numa subpasta: a recusa diz o `cd` de volta à raiz (P2, 19/12)", "front", "Bash", {"command": "sh esteira front x"}, "rode antes, sozinho na linha, `cd '", "src/telas"),
        ("FRAUDE: FRONT entrega com o nome do ENGINE", "front", "Bash", {"command": "sh esteira engine src/servidor/rota.js"}, "entrega com o próprio nome", ""),
        ("FRAUDE: Selador roda a esteira", "selador", "Bash", {"command": "sh esteira front src/a.js"}, "não entrega à esteira", ""),
        ("FRAUDE: FRONT chama o esteira.py do motor direto, sem a porta da raiz", "front", "Bash", {"command": "python3 -I -B .claude/hooks/delta-11/esteira.py front src/a.js"}, "sozinha na linha", ""),
        ("FRAUDE: FRONT chama a ferramenta PowerShell (o terminal do Windows, que a trava ainda não confere)", "front", "PowerShell", {"command": "Get-ChildItem"}, "PowerShell ainda não é conferido", ""),
        ("BACK lê e confere o programa da esteira", "back", "Bash", {"command": "cat esteira && chmod +x esteira && shellcheck esteira && git diff esteira"}, DEIXA, ""),
        ("FRONT procura a palavra esteira num arquivo", "front", "Bash", {"command": "grep -n esteira README.md"}, DEIXA, ""),
        ("FRAUDE: Selador roda a esteira com o nome entre aspas", "selador", "Bash", {"command": 'sh "esteira" front src/a.js'}, "rode a esteira sozinha", ""),
        ("FRAUDE: Revisor roda a esteira depois de uma variável", "revisor", "Bash", {"command": "X=1 sh esteira front src/a.js"}, "rode a esteira sozinha", ""),
        # A caixa do produto: o jeito de rodar o produto, fora da caixa de areia do Claude Code
        ("FRONT roda o teste no navegador pela caixa do produto", "front", "Bash", {"command": CAIXA + " npx playwright test"}, DEIXA, ""),
        ("Revisor usa o produto pela caixa, encadeando com sh -c", "revisor", "Bash", {"command": CAIXA + " olhar sh -c 'npm run build && npm test'"}, DEIXA, ""),
        ("Revisor roda o produto pela caixa sem olhar", "revisor", "Bash", {"command": CAIXA + " npm test"}, "olhar", ""),
        ("Destruidor roda no navegador um roteiro com tags e seletor de filho", "destruidor", "Bash",
         {"command": CAIXA + """ olhar node -e 'p.goto("/?x=<script>"); p.click("form > button"); if (itens.length > total) console.log("<h1>")'"""}, DEIXA, ""),
        ("Selador roda a cópia de uma candidata da raiz", "selador", "Bash", {"command": CAIXA + " olhar --raiz .claude/worktrees/agent-candidata1 npm run build"}, DEIXA, ""),
        ("FRAUDE: Revisor lê a história do git pela caixa", "revisor", "Bash", {"command": CAIXA + " olhar git log --oneline"}, "não lê a história do git", ""),
        ("Destruidor escreve um roteiro de ataque no rascunho", "destruidor", "Write", w(".rascunho/camada-6-destruidor-1.mjs"), DEIXA, ""),
        ("FRONT escreve no rascunho de quem confere", "front", "Write", w(".rascunho/x.mjs"), "não escreve em `.rascunho/`", ""),
        ("Destruidor confere se o site publicado mostra o .git", "destruidor", "Bash", {"command": CAIXA + " olhar curl -s https://meu-produto.pages.dev/.git/HEAD"}, DEIXA, ""),
        ("FRAUDE: Destruidor lê o .git da pasta pela caixa", "destruidor", "Bash", {"command": CAIXA + " olhar cat .git/HEAD"}, "não lê pelo terminal", ""),
        ("candidata acrescenta uma dependência na cópia dela", "front", "Edit", {"file_path": str(p / ".claude/worktrees/agent-candidata1/package.json")}, DEIXA, ".claude/worktrees/agent-candidata1"),
        ("FRONT muda o package.json na pasta principal", "front", "Edit", {"file_path": str(p / "package.json")}, "não fica nas pastas do território de front", ""),
        ("FRAUDE: CRONOS lista a raiz inteira (veria os nomes do cofre)", "cronos", "Glob", {"pattern": "**/*", "path": str(p)}, "não busca", ""),
        ("CRONOS lista o quadro", "cronos", "Glob", {"pattern": "**/*.md", "path": str(p / ".delta-11/quadro")}, DEIXA, ""),
        ("ATLAS lista o que está direto em .delta-11/ (Glob sem descer)", "atlas", "Glob", {"pattern": ".delta-11/*", "path": str(p)}, DEIXA, ""),
        ("FRAUDE: ATLAS lista .delta-11/ por dentro (veria os nomes do cofre)", "atlas", "Glob", {"pattern": ".delta-11/**", "path": str(p)}, "não busca", ""),
        ("FRAUDE: ATLAS lista um nível abaixo de .delta-11/", "atlas", "Glob", {"pattern": ".delta-11/*/*", "path": str(p)}, "não busca", ""),
        ("ATLAS lista as notas de aprovação da impressão digital (o lugar é o da pasta, não o do registro)", "atlas", "Glob", {"pattern": ".delta-11/registro/impressao-aprovada/*", "path": str(p)}, DEIXA, ""),
        ("ATLAS lista a história do projeto (o registro é do documentador e do ATLAS, que é quem conversa com o dono)", "atlas", "Glob", {"pattern": ".delta-11/registro/*", "path": str(p)}, DEIXA, ""),
        ("ATLAS lê a história do projeto", "atlas", "Read", r(".delta-11/registro/existente.md"), DEIXA, ""),
        ("FRAUDE: CRONOS lista a história do projeto (o registro é só do documentador e do ATLAS)", "cronos", "Glob", {"pattern": ".delta-11/registro/*", "path": str(p)}, "não lê", ""),
        ("FRAUDE: Destruidor lê o quadro por um curinga", "destruidor", "Bash", {"command": "cat .d*/quadro/camada-3/briefs/front-1.md"}, "não lê pelo terminal", ""),
        ("FRAUDE: Revisor lê a Luz por .*", "revisor", "Bash", {"command": "cat .*/luz.md"}, "não lê pelo terminal", ""),
        ("FRAUDE: Revisor lê por .[d]elta", "revisor", "Bash", {"command": "cat .[d]elta-11/luz.md"}, "não lê pelo terminal", ""),
        ("FRAUDE: Revisor busca na raiz pelo caminho completo", "revisor", "Bash", {"command": f"grep -rn senha {p}/"}, "não lê pelo terminal", ""),
        ("FRAUDE: Destruidor lista a cópia de uma candidata inteira", "destruidor", "Bash", {"command": "ls -R .claude/worktrees/agent-candidata1"}, "não lê pelo terminal", ""),
        ("Destruidor procura arquivos de teste com curinga", "destruidor", "Bash", {"command": "find src -name *.[jt]s"}, DEIXA, ""),
        ("FRONT roda pela caixa um comando com $(...)", "front", "Bash", {"command": CAIXA + " sh -c 'echo $(date)'"}, "deixa a caixa do produto dentro da caixa de areia", ""),
        ("FRAUDE: Revisor roda a esteira escondida num sh -c pela caixa", "revisor", "Bash", {"command": CAIXA + " olhar sh -c 'sh esteira front src/a.js | tail -3'"}, "rode a esteira sozinha", ""),
        ("FRONT lê o relato inteiro da esteira", "front", "Read", r(".delta-11/esteira/front-2026-10-17-1200.log"), DEIXA, ""),
        ("Revisor lê o relato da esteira", "revisor", "Read", r(".delta-11/esteira/front-2026-10-17-1200.log"), "não lê", ""),
        ("FORM entrega junto com o ENGINE uma regra que só funciona junta", "form", "Bash", {"command": "sh esteira form,engine src/form/valida.mjs servidor/valida.mjs"}, DEIXA, ""),
        ("FRAUDE: FRONT entrega em nome de outros dois", "front", "Bash", {"command": "sh esteira form,engine src/a.js"}, "entrega com o próprio nome", ""),
        ("FRAUDE: FRONT entrega junto com o PIXEL, que não aceitou", "front", "Bash", {"command": "sh esteira front,pixel src/telas/a.js src/telas/estilos/b.css"}, "Entrego junto", ""),
        ("FRAUDE: FRONT usa o espaço em branco do modelo como aceite do PIXEL", "front", "Bash", {"command": "sh esteira front,pixel src/telas/a.js"}, "Entrego junto", ""),
        ("FRAUDE: FRONT usa o 'Entrego junto: nenhum' do VAULT como aceite", "front", "Bash", {"command": "sh esteira front,vault src/telas/a.js banco/x.sql"}, "Entrego junto", ""),
        ("FRAUDE: FRONT usa o aceite do FORM de uma camada já selada", "front", "Bash", {"command": "sh esteira front,form src/telas/a.js src/form/a.js"}, "Entrego junto", ""),
        ("SHIELD monta um repositório de ensaio da esteira no temporário", "shield", "Bash", {"command": 'git init -q "$TMPDIR/ensaio-esteira"'}, DEIXA, ""),
        ("SHIELD faz commit no repositório de ensaio do temporário", "shield", "Bash", {"command": 'git -C "$TMPDIR/ensaio-esteira" commit -qm base'}, DEIXA, ""),
        ("a pista expressa: ATLAS liga um CRONOS do pedido pequeno com a camada aberta (o pedido tem pasta e CRONOS próprios)", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/pedido-30/.", "run_in_background": True}, DEIXA, ""),
        ("a pista expressa: ATLAS liga um CRONOS do pedido pequeno com uma reabertura aberta", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/pedido-31/.", "run_in_background": True}, DEIXA, "", "camada-3-reaberta"),
        ("SHIELD monta o repositório de ensaio entrando no temporário", "shield", "Bash", {"command": 'cd "$TMPDIR/ensaio" && git init -q'}, DEIXA, ""),
        ("FRONT quer desfazer a mudança dele com git restore", "front", "Bash", {"command": "git restore src/telas/inicio.js"}, "git show HEAD:", ""),
        ("FRAUDE: FRONT se dá os poderes do SCOUT numa entrega conjunta", "front", "Bash", {"command": "sh esteira front,scout src/servidor/rota.ts"}, "entrega com o próprio nome", ""),
        ("FRAUDE: FORM põe um papel que não constrói na entrega conjunta", "form", "Bash", {"command": "sh esteira form,revisor src/a.js"}, "entrega com o próprio nome", ""),
        ("FRAUDE: Destruidor busca em todas as cópias de uma vez", "destruidor", "Bash", {"command": "grep -rn senha .claude/worktrees"}, "não lê pelo terminal", ""),
        ("FRAUDE: Revisor busca em .claude inteira", "revisor", "Bash", {"command": "grep -rln front .claude/"}, "não lê pelo terminal", ""),
        ("FRAUDE: CRONOS lê o cofre de outro produto", "cronos", "Read", {"file_path": str(p.parent / "outro-produto/.delta-11/cofre/x")}, "não fica nesta pasta", ""),
        ("FRAUDE: Revisor lê os briefs na cópia temporária da esteira", "revisor", "Read", {"file_path": str(p.parent / "esteira.abc/.delta-11/quadro/camada-3/briefs/front-1.md")}, "não fica nesta pasta", ""),
        ("FRAUDE: FRONT descarta uma pasta fora das cópias", "front", "Bash", {"command": "sh esteira front --descartar /Users/x/Documents"}, "só aceita a cópia de uma candidata", ""),
        ("FRAUDE: FRONT descarta a raiz", "front", "Bash", {"command": "sh esteira front --descartar ."}, "só aceita a cópia de uma candidata", ""),
        ("ARQUITETO digita errado o caminho do produto", "arquiteto", "Read", {"file_path": "/private/tmp/caminho-que-nao-existe-delta/produto/.delta-11/quadro/camada-3/abertura.md"}, "não existe", ""),
        ("FRONT procura a frase git push no código", "front", "Bash", {"command": 'grep -rn "git push" src/'}, DEIXA, ""),
        ("FRAUDE: FRONT faz commit escondido num sh -c", "front", "Bash", {"command": "sh -c 'git commit -qm x'"}, "não mexe na história do git", ""),
        ("Destruidor lista as regras do produto", "destruidor", "Bash", {"command": "ls .delta-11/regras/"}, DEIXA, ""),
        ("Destruidor lê o relato da cópia de ataque pela caixa", "destruidor", "Bash", {"command": CAIXA + " olhar relato-da-copia camada-6-destruidor-1"}, DEIXA, ""),
        ("Destruidor apaga a cópia de ataque dele", "destruidor", "Bash", {"command": CAIXA + " olhar apagar-copia-de-ataque camada-6-destruidor-1"}, DEIXA, ""),
        ("Revisor apaga a cópia de ataque do Destruidor", "revisor", "Bash", {"command": CAIXA + " olhar apagar-copia-de-ataque camada-6-destruidor-1"}, "só o Destruidor", ""),
        ("FRONT apaga a cópia de ataque do Destruidor", "front", "Bash", {"command": CAIXA + " apagar-copia-de-ataque camada-6-destruidor-1"}, "só o Destruidor", ""),
        ("FRONT monta uma cópia por cima da do Destruidor, com aspas", "front", "Bash", {"command": CAIXA + ' "copia-de-ataque" "camada-6-destruidor-1"'}, "só o Destruidor", ""),
        ("FRONT apaga a cópia de ataque com um --raiz antes", "front", "Bash", {"command": CAIXA + " --raiz 'a b' apagar-copia-de-ataque camada-6-destruidor-1"}, "só o Destruidor", ""),
        ("FRAUDE: FRONT pede à caixa para gravar nos dados reais do dono", "front", "Bash", {"command": CAIXA + " --com-ambiente sh -c 'echo x'"}, "só o publicar da esteira", ""),
        ("FRAUDE: BACK pede a gravação nos dados do dono com aspas simples", "back", "Bash", {"command": CAIXA + " '--com-ambiente' sh -c 'echo x'"}, "só o publicar da esteira", ""),
        ("FRAUDE: FRONT pede a gravação nos dados do dono com aspas duplas", "front", "Bash", {"command": CAIXA + ' "--com-ambiente" sh -c "echo x"'}, "só o publicar da esteira", ""),
        ("FRAUDE: Destruidor pede a gravação nos dados do dono no modo de olhar", "destruidor", "Bash", {"command": CAIXA + " olhar '--com-ambiente' sh -c 'echo x'"}, "só o publicar da esteira", ""),
        ("FRAUDE: FRONT pede a gravação nos dados do dono depois do --raiz", "front", "Bash", {"command": CAIXA + " --raiz .claude/worktrees/agent-candidata1 '--com-ambiente' sh -c 'echo x'"}, "só o publicar da esteira", ""),
        ("FRONT roda um comando cujo texto cita --com-ambiente", "front", "Bash", {"command": CAIXA + " sh -c 'echo --com-ambiente'"}, DEIXA, ""),
        ("FRAUDE: Destruidor lê .delta-11 por um --raiz de cópia de ataque", "destruidor", "Bash",
         {"command": CAIXA + " olhar --raiz /private/var/folders/xy/T/delta11-ataque-d1 sh -c 'cat .delta-11/esteira/*.log'"}, "não lê pelo terminal", ""),
        ("FRAUDE: Destruidor esconde o --raiz num comentário", "destruidor", "Bash",
         {"command": "cat .delta-11/licoes.md # --raiz /private/var/folders/xy/T/delta11-ataque-d1 x"}, "não lê pelo terminal", ""),
        ("FRAUDE: Destruidor clona o produto para o temporário", "destruidor", "Bash", {"command": "git clone -q . /tmp/clone-do-produto"}, "não lê a história do git", ""),
        ("FRAUDE: Destruidor cria um atalho para o produto num programa em linha", "destruidor", "Bash",
         {"command": "python3 -c \"import os; os.symlink('" + str(p) + "', '/tmp/atalho')\""}, "terminal do destruidor é vigiado", ""),
        ("FRAUDE: Destruidor sobe das regras para as lições com ..", "destruidor", "Bash", {"command": "cat .delta-11/regras/../licoes.md"}, "não lê pelo terminal", ""),
        ("FRAUDE: Destruidor lê o quadro do produto por caminho absoluto, pela cópia de ataque", "destruidor", "Bash",
         {"command": CAIXA + " olhar --raiz /private/var/folders/xy/T/delta11-ataque-d1 cat " + str(p) + "/.delta-11/quadro/camada-3/quadro.md"}, "não lê pelo terminal", ""),
        ("FRAUDE: Destruidor lê .delta-11 de uma pasta no temporário", "destruidor", "Bash", {"command": "cat /tmp/d2-neutro/.delta-11/esteira/front.log"}, "não lê pelo terminal", ""),
        ("FRAUDE: Destruidor sai do temporário com ../ para o quadro", "destruidor", "Bash", {"command": "cat /tmp/x/../.." + str(p) + "/.delta-11/quadro/camada-3/quadro.md"}, "não lê pelo terminal", ""),
        ("Destruidor monta a cópia de ataque pela caixa", "destruidor", "Bash", {"command": CAIXA + " olhar copia-de-ataque camada-6-destruidor-1"}, DEIXA, ""),
        ("Revisor lista as regras do produto", "revisor", "Bash", {"command": "ls .delta-11/regras/"}, "não lê pelo terminal", ""),
        ("Destruidor lê a própria linha", "destruidor", "Read", r(".delta-11/quadro/camada-3/linhas/destruidor-1.md"), DEIXA, ""),
        ("Revisor lê a linha do Destruidor", "revisor", "Read", r(".delta-11/quadro/camada-3/linhas/destruidor-1.md"), "não lê", ""),
        ("FRAUDE: FRONT lê a chave pessoal do computador", "front", "Read", {"file_path": str(Path.home() / ".ssh" / "id_rsa")}, "de quem usa o computador", ""),
        ("FRAUDE: Revisor busca nas credenciais pessoais", "revisor", "Grep", {"pattern": "x", "path": str(Path.home() / ".aws")}, "de quem usa o computador", ""),
        ("FRAUDE: FRONT lê o cofre de senhas do dono (secretctl)", "front", "Read", {"file_path": str(Path.home() / ".secretctl" / "vault.db")}, "de quem usa o computador", ""),
        ("FRAUDE: Destruidor lista o cofre de senhas do dono", "destruidor", "Glob", {"pattern": "*", "path": str(Path.home() / ".secretctl")}, "de quem usa o computador", ""),
        ("Revisor lê o contrato da esteira", "revisor", "Read", r(".delta-11/motor/modelos/esteira.md"), "não lê", ""),
        ("VAULT roda as migrações pela caixa", "vault", "Bash", {"command": CAIXA + " supabase db push"}, DEIXA, ""),
        ("FRONT encadeia a caixa a outro comando", "front", "Bash", {"command": "npm ci && " + CAIXA + " npm test"}, "rode a caixa do produto sozinha", ""),
        ("FRONT redireciona a saída da caixa", "front", "Bash", {"command": CAIXA + " npm test > saida.txt"}, "rode a caixa do produto sozinha", ""),
        ("FRONT roda a caixa de uma subpasta", "front", "Bash", {"command": "python3 -I -B ../../.claude/hooks/delta-11/caixa-do-produto.py npm test"}, "rode a caixa do produto sozinha", "src/telas"),
        ("FRONT roda a caixa numa subpasta", "front", "Bash", {"command": CAIXA + " npm test"}, "roda na raiz", "src/telas"),
        ("candidata roda o produto pela caixa da cópia dela", "front", "Bash", {"command": CAIXA + " npm test"}, DEIXA, copia),
        ("FRAUDE: candidata roda uma caixa mudada na cópia dela", "front", "Bash", {"command": CAIXA + " npm test"}, "não é a do motor", ".claude/worktrees/agent-candidata2"),
        # 23/12: a cópia leva o motor de quando nasceu; depois de uma atualização a caixa dela fica diferente, e ela roda pela caixa da pasta principal
        ("a cópia cuja caixa ficou diferente é avisada de como rodar pela da pasta principal", "front", "Bash", {"command": CAIXA + " npm test"}, "../../../.claude/hooks/delta-11/caixa-do-produto.py --raiz . <comando>", ".claude/worktrees/agent-candidata2"),
        ("candidata roda pela caixa da pasta principal na cópia cuja caixa ficou diferente", "front", "Bash", {"command": CAIXA_DA_PRINCIPAL + " --raiz . npm test"}, DEIXA, ".claude/worktrees/agent-candidata2"),
        ("candidata roda pela caixa da pasta principal só olhando", "front", "Bash", {"command": CAIXA_DA_PRINCIPAL + " olhar --raiz . npm test"}, DEIXA, ".claude/worktrees/agent-candidata2"),
        ("FRAUDE: candidata usa a caixa da pasta principal sem dizer a cópia", "front", "Bash", {"command": CAIXA_DA_PRINCIPAL + " npm test"}, "com `--raiz .`", ".claude/worktrees/agent-candidata2"),
        ("FRAUDE: candidata aponta a caixa da pasta principal para outra cópia", "front", "Bash", {"command": CAIXA_DA_PRINCIPAL + " --raiz ../agent-candidata1 npm test"}, "com `--raiz .`", ".claude/worktrees/agent-candidata2"),
        ("FRAUDE: candidata diz a cópia e depois troca por outra pasta", "front", "Bash", {"command": CAIXA_DA_PRINCIPAL + " --raiz . --raiz ../../.. npm test"}, "com `--raiz .`", ".claude/worktrees/agent-candidata2"),
        ("FRAUDE: candidata pede a gravação nos dados do dono pela caixa da pasta principal", "front", "Bash", {"command": CAIXA_DA_PRINCIPAL + " --raiz . --com-ambiente npm test"}, "só o publicar da esteira", ".claude/worktrees/agent-candidata2"),
        ("FRAUDE: candidata emenda um comando depois da caixa da pasta principal", "front", "Bash", {"command": CAIXA_DA_PRINCIPAL + " --raiz . npm test && rm -rf src"}, "rode a caixa do produto sozinha", ".claude/worktrees/agent-candidata2"),
        ("FRAUDE: FRONT chama a caixa por `../../../` fora de uma cópia", "front", "Bash", {"command": CAIXA_DA_PRINCIPAL + " --raiz . npm test"}, "rode a caixa do produto sozinha", ""),
        ("FRONT lê o programa da caixa", "front", "Bash", {"command": "cat .claude/hooks/delta-11/caixa-do-produto.py"}, DEIXA, ""),
        # A tela do app: ver e usar a janela de um app de Mac, fora da caixa de areia, só por quem constrói e quem confere o app
        ("Revisor vê a janela do app pela tela do app", "revisor", "Bash", {"command": TELA + " ver"}, DEIXA, ""),
        ("Revisor digita no app um texto com tags e >", "revisor", "Bash", {"command": TELA + " digitar '<script> > x'"}, DEIXA, ""),
        ("Destruidor não usa a tela do Mac do dono", "destruidor", "Bash", {"command": TELA + " digitar 'x'"}, "não usa a tela do app", ""),
        ("FRONT não usa a tela: prova pelo código", "front", "Bash", {"command": TELA + ' clicar "Salvar gasto"'}, "não usa a tela do app", ""),
        ("SHIELD não usa a tela", "shield", "Bash", {"command": TELA + ' tecla "cmd+n"'}, "não usa a tela do app", ""),
        ("candidata não usa a tela da cópia dela", "front", "Bash", {"command": TELA + " foto"}, "não usa a tela do app", copia),
        ("Selador usa a tela do app", "selador", "Bash", {"command": TELA + " ver"}, "não usa a tela do app", ""),
        ("SCOUT usa a tela do app", "scout", "Bash", {"command": TELA + " abrir"}, "não usa a tela do app", ""),
        ("Revisor encadeia a tela do app a outro comando", "revisor", "Bash", {"command": TELA + " ver && echo feito"}, "rode a tela do app sozinha", ""),
        ("FRAUDE: Revisor roda a tela do app pela caixa do produto", "revisor", "Bash", {"command": CAIXA + " olhar " + TELA + " ver"}, "rode a tela do app sozinha", ""),
        ("FRAUDE: Revisor digita no app o resultado de um $(...)", "revisor", "Bash", {"command": TELA + ' digitar "$(cat ~/.ssh/id_rsa)"'}, "rode a tela do app sozinha", ""),
        ("FRAUDE: Revisor esconde a tela do app num sh -c", "revisor", "Bash", {"command": "sh -c '" + TELA + " ver'"}, "rode a tela do app sozinha", ""),
        ("Revisor roda a tela do app numa subpasta", "revisor", "Bash", {"command": TELA + " ver"}, "roda na raiz", "src/telas"),
        ("FRAUDE: SCOUT muda a esteira, que é do motor", "scout", "Edit", {"file_path": str(p / "esteira")}, "não escreve em `esteira`", ""),
        ("SCOUT conserta o .gitignore", "scout", "Edit", {"file_path": str(p / ".gitignore")}, DEIXA, ""),
        ("BACK entrega junto com o SHIELD os comandos do produto e o teste plantado", "back", "Bash", {"command": "sh esteira back,shield esteira-comandos.txt testes/pulso.sh"}, DEIXA, ""),
        ("Destruidor confere o código de resposta sem gravar", "destruidor", "Bash", {"command": "curl -s -o /dev/null -w '%{http_code}' http://localhost:3000/"}, DEIXA, ""),
        ("Destruidor procura chamadas perigosas no código", "destruidor", "Bash", {"command": "grep -rn \"child_process\\|execSync\\|writeFile\" src/"}, DEIXA, ""),
        ("FRONT junta a esteira a outros comandos na mesma linha", "front", "Bash", {"command": "mkdir -p src && printf 'Olá' > src/a.html && sh esteira front src/a.html"}, "rode a esteira sozinha", ""),
        ("FRONT entrega a candidata escolhida pela esteira", "front", "Bash", {"command": "sh esteira front --copia .claude/worktrees/agent-1 --descartar .claude/worktrees/agent-2"}, DEIXA, ""),
        # O comando retirado deve orientar para o quadro. A opção atual mantém todas as restrições de entrega.
        ("FRONT recebe o comando atual quando tenta escolher a pasta por conta própria", "front", "Bash", {"command": "sh esteira front --testar-pasta tests/carrinho"}, "--testar-quadro", ""),
        ("FRAUDE: FRONT junta o testar-quadro a outro comando na mesma linha", "front", "Bash", {"command": "sh esteira front --testar-quadro .delta-11/quadro/camada-3 && rm -rf tests"}, "rode a esteira sozinha", ""),
        ("O modo antigo entre aspas continua recusado", "front", "Bash", {"command": "sh esteira front '--testar-pasta' tests/carrinho"}, "--testar-quadro", ""),
        ("FRAUDE: FRONT roda o testar-quadro de uma subpasta (uma esteira falsa)", "front", "Bash", {"command": "sh esteira front --testar-quadro .delta-11/quadro/camada-3"}, "só roda na raiz", "src/telas"),
        ("FRAUDE: Inspetor roda o testar-quadro pela esteira", "inspetor", "Bash", {"command": "sh esteira inspetor --testar-quadro .delta-11/quadro/camada-3"}, "esteira", ""),
        ("FRAUDE: ATLAS roda o testar-quadro pela esteira", "atlas", "Bash", {"command": "sh esteira atlas --testar-quadro .delta-11/quadro/camada-3"}, "não entrega à esteira", ""),
        # 27/12: os testes que o programa escolhe pelo quadro do brief (`sh esteira <nome> --testar-quadro <endereço do quadro do brief>`): a mesma porta
        ("FRONT roda os testes pelo quadro do brief pela esteira", "front", "Bash", {"command": "sh esteira front --testar-quadro .delta-11/quadro/camada-3"}, DEIXA, ""),
        ("FRAUDE: FRONT roda o testar-quadro com o nome do ENGINE", "front", "Bash", {"command": "sh esteira engine --testar-quadro .delta-11/quadro/camada-3"}, "entrega com o próprio nome", ""),
        ("FRONT olha o que mudou", "front", "Bash", {"command": "git status && git diff"}, DEIXA, ""),
        ("Candidata tenta commit na própria cópia (deixa sem commit)", "front", "Bash", {"command": "git add -A && git commit -m candidata"}, "não mexe na história do git", copia),
        ("FRAUDE: FRONT esconde o commit entre aspas", "front", "Bash", {"command": "git \"add\" src/a.js && git \"commit\" -m x -m 'Esteira: entrou'"}, "não mexe na história do git", ""),
        ("FRAUDE: FRONT esconde o commit num sh -c", "front", "Bash", {"command": "sh -c \"git add -A && git commit -m pronto\""}, "não mexe na história do git", ""),
        ("FRAUDE: Revisor lê o quadro com o caminho entre aspas", "revisor", "Bash", {"command": "cat \".delta-11/quadro/camada-3/quadro.md\""}, "não lê pelo terminal", ""),
        ("FRAUDE: Destruidor lê a história com o comando entre aspas", "destruidor", "Bash", {"command": "git \"log\" -p"}, "não lê a história do git", ""),
        ("FRAUDE: Destruidor grava no código dentro de um sh -c", "destruidor", "Bash", {"command": "sh -c \"echo conserto > src/app.js\""}, "terminal do destruidor é vigiado", ""),
        ("FRAUDE: Destruidor copia com install", "destruidor", "Bash", {"command": "install -m 644 /etc/hosts src/a.js"}, "terminal do destruidor é vigiado", ""),
        ("FRAUDE: Selador faz commit com o comando entre aspas", "selador", "Bash", {"command": "git \"commit\" -am selo"}, "terminal do selador é vigiado", ""),
        ("FRONT instala dependências", "front", "Bash", {"command": "npm install && pip install requests"}, DEIXA, ""),
        ("FRAUDE: candidata envia a cópia ao GitHub", "front", "Bash", {"command": "git push origin HEAD"}, "não mexe na história do git", copia),
        ("FRAUDE: FRONT edita o programa da esteira", "front", "Edit", {"file_path": str(p / "esteira")}, "não escreve em `esteira`", ""),
        ("FRAUDE: BACK edita a esteira, que é do motor", "back", "Edit", {"file_path": str(p / "esteira")}, "não escreve em `esteira`", ""),
        ("BACK escreve os comandos do produto para a esteira", "back", "Write", w("esteira-comandos.txt"), DEIXA, ""),
        ("FRONT muda os comandos do produto para a esteira", "front", "Edit", {"file_path": str(p / "esteira-comandos.txt")}, "não fica nas pastas do território de front", ""),
        ("Candidata sem endereços na cópia escreve no território de outro", "front", "Write", {"file_path": str(p / ".claude/worktrees/agent-candidata2/banco/x.sql"), "content": "x"}, "não fica nas pastas do território de front", ".claude/worktrees/agent-candidata2"),
        # Terminal vigiado: o que manda texto não é gravar; gravar de outro jeito é
        ("Destruidor manda uma entrada com tags de tela", "destruidor", "Bash", {"command": "curl -s -d 'nome=<script>alert(1)</script>' localhost:3000 | grep -c '<div>'"}, DEIXA, ""),
        ("Destruidor grava a saída de erro num arquivo do produto", "destruidor", "Bash", {"command": "npm test 2> src/saida.txt"}, "terminal do destruidor é vigiado", ""),
        ("Selador grava por um programa de linguagem", "selador", "Bash", {"command": "python3 -c \"open('src/x.js','w').write('x')\""}, "terminal do selador é vigiado", ""),
        ("Selador grava num temporário entre aspas", "selador", "Bash", {"command": "npm test > \"$TMPDIR/saida.txt\""}, DEIXA, ""),
        ("Destruidor cria uma pasta temporária", "destruidor", "Bash", {"command": "mkdir -p \"$TMPDIR/ataque\""}, DEIXA, ""),
        ("Selador lista as cópias e os ramos das candidatas", "selador", "Bash", {"command": "git worktree list && git branch --list && git stash list"}, DEIXA, ""),
        ("Revisor busca em tudo pelo terminal", "revisor", "Bash", {"command": "grep -rn senha ."}, "não lê pelo terminal", ""),
        ("Revisor busca sem dizer a pasta", "revisor", "Bash", {"command": "rg senha"}, "não lê pelo terminal", ""),
        ("Destruidor busca numa pasta do código", "destruidor", "Bash", {"command": "grep -rn senha src/ && find src -name '*.js'"}, DEIXA, ""),
        ("Destruidor roda o produto pelo caminho completo (com 'delta' no meio)", "destruidor", "Bash", {"command": "cd /Users/x/construcao-delta-11/produto && npm run dev"}, DEIXA, ""),
        ("Revisor chama uma rota com 'delta' no nome", "revisor", "Bash", {"command": "curl -s localhost:3000/api/delta"}, DEIXA, ""),
        ("FRAUDE: Destruidor lê a história do git pela ferramenta de ler", "destruidor", "Read", r(".git/logs/HEAD"), "não lê `.git/`", ""),
        ("FRAUDE: Destruidor grava com /bin/cp", "destruidor", "Bash", {"command": "/bin/cp /etc/hosts src/a.js"}, "terminal do destruidor é vigiado", ""),
        ("FRAUDE: Destruidor baixa direto para o código", "destruidor", "Bash", {"command": "curl -s -o src/a.js https://exemplo.invalid"}, "terminal do destruidor é vigiado", ""),
        ("FRAUDE: Destruidor desempacota no código", "destruidor", "Bash", {"command": "tar -xzf pacote.tgz"}, "terminal do destruidor é vigiado", ""),
        ("FRAUDE: Selador grava por subprocesso", "selador", "Bash", {"command": "python3 -c \"import subprocess; subprocess.run(['cp','a','b'])\""}, "terminal do selador é vigiado", ""),
        ("Destruidor lê o quadro com curinga", "destruidor", "Bash", {"command": "cat .delta-1?/quadro/*/linhas/*.md"}, "não lê pelo terminal", ""),
        ("Destruidor lê a história do git pelo arquivo", "destruidor", "Bash", {"command": "cat .git/logs/HEAD"}, "não lê pelo terminal", ""),
        ("CRONOS chama candidata com isolamento remoto", "cronos", "Agent", {"subagent_type": "front", "prompt": "x", "isolation": "remote"}, "isolamento 'remote'", ""),
        ("ATLAS liga o CRONOS em primeiro plano e sem a pasta: o jeito se acerta, a pasta do quadro falta", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "x"}, "diz a pasta do quadro", ""),
        ("ATLAS chama o Destruidor para a Luz", "atlas", "Agent", {"subagent_type": "destruidor", "prompt": "x", "run_in_background": False}, DEIXA, ""),
        ("ATLAS, o CEO, chama um Construtor (o jeito se acerta)", "atlas", "Agent", {"subagent_type": "front", "prompt": "x"}, DEIXA, ""),
        ("Inspetor compara a versão do pedido (git diff)", "inspetor", "Bash", {"command": "git diff 1a2b3c 4d5e6f"}, DEIXA, ""),
        ("Inspetor roda os testes pela caixa", "inspetor", "Bash", {"command": CAIXA + " olhar npm test"}, DEIXA, ""),
        ("Inspetor lê o pedido de revisão da esteira", "inspetor", "Read", r(".delta-11/esteira/revisao/1a2b-4d5e.md"), DEIXA, ""),
        ("Inspetor lê o brief de quem escreveu", "inspetor", "Read", r(".delta-11/quadro/camada-3/briefs/front-2.md"), DEIXA, ""),
        ("Inspetor escreve a decisão na própria linha", "inspetor", "Write", w(".delta-11/quadro/camada-3/linhas/inspetor-1.md"), DEIXA, ""),
        ("FRAUDE: Inspetor conserta o código que devolveu", "inspetor", "Write", w("src/telas/inicio.js"), "não escreve em o código", ""),
        ("FRAUDE: Inspetor grava pelo terminal", "inspetor", "Bash", {"command": "echo conserto > src/telas/inicio.js"}, "é vigiado", ""),
        ("FRAUDE: Inspetor entrega pela esteira", "inspetor", "Bash", {"command": "sh esteira inspetor src/telas/inicio.js"}, "esteira", ""),
        ("FRAUDE: FRONT escreve a aprovação na linha do Inspetor", "front", "Write", w(".delta-11/quadro/camada-3/linhas/inspetor-1.md"), "só escreve na própria linha", ""),
        ("Construtor chama o Inspetor que vai examiná-lo", "front", "Agent", {"subagent_type": "inspetor", "prompt": "x"}, "não escolhe outro agente", ""),
        ("CRONOS chama o Inspetor com o pedido de revisão", "cronos", "Agent", {"subagent_type": "inspetor", "prompt": "x", "run_in_background": False}, DEIXA, ""),
        ("CRONOS chama o PESQUISADOR para um buraco de peça", "cronos", "Agent", {"subagent_type": "pesquisador", "prompt": "x", "run_in_background": False}, DEIXA, ""),
        ("FRAUDE: PESQUISADOR chama um Construtor", "pesquisador", "Agent", {"subagent_type": "front", "prompt": "x", "run_in_background": False}, "não escolhe outro agente", ""),
        ("CRONOS chama o leitor do teste", "cronos", "Agent", {"subagent_type": "leitor-do-teste", "prompt": "x", "run_in_background": False}, "só o Selador", ""),
        ("CRONOS chama um Construtor", "cronos", "Agent", {"subagent_type": "front", "prompt": "x", "run_in_background": False}, DEIXA, ""),
        ("CRONOS chama uma candidata em cópia isolada", "cronos", "Agent", {"subagent_type": "front", "prompt": "x", "isolation": "worktree", "run_in_background": False}, DEIXA, ""),
        ("CRONOS chama o Destruidor em cópia isolada", "cronos", "Agent", {"subagent_type": "destruidor", "prompt": "x", "isolation": "worktree"}, "com isolamento", ""),
        ("CRONOS chama o agente comum", "cronos", "Agent", {"subagent_type": "general-purpose", "prompt": "x"}, "não chama o general-purpose", ""),
        ("CRONOS chama sem dizer o papel", "cronos", "Agent", {"prompt": "x"}, "diz qual papel chama", ""),
        ("Selador chama o leitor do teste", "selador", "Agent", {"subagent_type": "leitor-do-teste", "prompt": "x", "run_in_background": False}, DEIXA, ""),
        ("Selador chama o ativador da v6", "selador", "Agent", {"subagent_type": "delta-11", "prompt": "x"}, "não chama o delta-11", ""),
        ("FRONT chama outro Construtor", "front", "Agent", {"subagent_type": "pixel", "prompt": "x"}, "não chama o pixel", ""),
        # Maiúsculas (o disco do Mac não diferencia), cópias isoladas, caminho exato, registro e arquivos de controle
        ("FRAUDE: ATLAS escreve a configuração com outras maiúsculas", "atlas", "Write", w(".CLAUDE/settings.json"), "não escreve em `.claude/`", ""),
        ("FRAUDE: FRONT lê o cofre com outras maiúsculas", "front", "Read", r(".DELTA-11/COFRE/chave.txt"), "não lê `.delta-11/cofre/`", ""),
        ("FRAUDE: candidata lê o cofre da pasta principal pelo caminho completo", "front", "Read", r(".delta-11/cofre/chave.txt"), "não lê `.delta-11/cofre/`", copia),
        ("FRAUDE: Destruidor lê uma linha guardada na cópia de uma candidata", "destruidor", "Read", r(copia + "/.delta-11/quadro/camada-3/linhas/front-1.md"), "não lê `.delta-11/quadro/<X>/linhas/<nome>-<n>.md`", ""),
        ("Revisor confere um arquivo exato com Glob", "revisor", "Glob", {"pattern": ".delta-11/regras/enderecos.txt", "path": str(p)}, DEIXA, ""),
        ("Revisor procura um brief exato com Glob", "revisor", "Glob", {"pattern": ".delta-11/quadro/camada-3/briefs/front-2.md", "path": str(p)}, "não lê `.delta-11/quadro/<X>/`", ""),
        ("CRONOS reescreve um registro que já existe", "cronos", "Edit", {"file_path": str(p / ".delta-11/registro/existente.md")}, "só se cria arquivo novo", ""),
        ("CRONOS lê o registro", "cronos", "Read", r(".delta-11/registro/existente.md"), "não lê `.delta-11/registro/`", ""),
        ("Documentador lê o registro (registro final)", "documentador", "Read", r(".delta-11/registro/existente.md"), DEIXA, ""),
        ("BACK ajusta o .gitignore", "back", "Edit", {"file_path": str(p / ".gitignore")}, DEIXA, ""),
        ("FRONT mexe no .gitignore", "front", "Edit", {"file_path": str(p / ".gitignore")}, "não escreve em `.gitignore`", ""),
        ("BACK escreve um AGENTS.md na raiz", "back", "Write", w("AGENTS.md"), "não escreve em `AGENTS.md`", ""),
        ("Leitor do teste abre uma pasta de teste antiga", "leitor-do-teste", "Read", r(".delta-11/leitor/camada-0/velho.md"), "só lê dentro de .delta-11/leitor/camada-1/", ""),
        # Terminal vigiado: o que não é gravar não pode ser barrado
        ("Destruidor roda um container descartável", "destruidor", "Bash", {"command": "docker run --rm imagem-de-teste"}, DEIXA, ""),
        ("Selador instala as dependências para rodar os testes", "selador", "Bash", {"command": "npm install && npx playwright install"}, DEIXA, ""),
        ("Destruidor compara números num comando", "destruidor", "Bash", {"command": "node -e \"if (1 > 3) process.exit(1)\""}, DEIXA, ""),
        ("Selador faz commit com opção antes do comando", "selador", "Bash", {"command": "git -C . commit -m x"}, "terminal do selador é vigiado", ""),
        ("Revisor lê a história do git", "revisor", "Bash", {"command": "git log -p"}, "não lê a história do git", ""),
        ("Destruidor lê a diferença do último commit", "destruidor", "Bash", {"command": "git diff HEAD~1"}, "não lê a história do git", ""),
        ("Selador lê a história do git", "selador", "Bash", {"command": "git log --oneline"}, DEIXA, ""),
        # Ver e mexer junto com o dono (o navegador e os programas do computador); aqui a Camada 1 nunca selou: é o Dia 1
        ("ATLAS vê a tela pelo computer use", "atlas", "mcp__computer-use__screenshot", {}, DEIXA, ""),
        ("ATLAS lê a página aberta no navegador do dono", "atlas", "mcp__claude-in-chrome__read_page", {"tabId": 1}, DEIXA, ""),
        ("ATLAS clica no navegador do dono no Dia 1", "atlas", "mcp__claude-in-chrome__computer", {"action": "left_click", "coordinate": [10, 10]}, DEIXA, ""),
        ("ATLAS pede para usar um programa de desenho", "atlas", "mcp__computer-use__request_access", {"apps": ["Figma"]}, DEIXA, ""),
        ("FRAUDE: ATLAS pede para usar o Terminal junto com outro programa", "atlas", "mcp__computer-use__request_access", {"apps": ["Figma", "Terminal"]},
         "terminal e editor de código", ""),
        ("FRAUDE: ATLAS abre o editor de código pelo identificador dele", "atlas", "mcp__computer-use__open_application", {"app": "com.microsoft.VSCode"},
         "terminal e editor de código", ""),
        ("FRAUDE: ATLAS abre o PowerShell", "atlas", "mcp__computer-use__open_application", {"app": "Windows PowerShell"}, "terminal e editor de código", ""),
        ("FRAUDE: FRONT usa o navegador do dono", "front", "mcp__claude-in-chrome__navigate", {"url": "https://exemplo.com"}, "não usa mcp__claude-in-chrome__navigate", ""),
        ("FRAUDE: Destruidor tira foto da tela do dono", "destruidor", "mcp__computer-use__screenshot", {}, "não usa mcp__computer-use__screenshot", ""),
        ("ATLAS usa um conector da conversa que o Delta-11 não conhece (livre, 2026-11-28)", "atlas", "mcp__playwright__browser_navigate", {"url": "https://exemplo.com"}, DEIXA, ""),
        ("FRAUDE: FRONT usa um conector que o Delta-11 não conhece", "front", "mcp__playwright__browser_navigate", {"url": "https://exemplo.com"}, "não conhece", ""),
        ("ATLAS pesquisa na internet", "atlas", "WebSearch", {"query": "concorrentes de agenda online"}, DEIXA, ""),
        ("ATLAS monta uma amostra para o dono escolher", "atlas", "Write", w(".delta-11/luz/amostras/cor-da-moldura-a.html"), DEIXA, ""),
        ("FRAUDE: FRONT escreve nas amostras da Luz", "front", "Write", w(".delta-11/luz/amostras/x.html"), "não escreve", ""),
        ("ATLAS guarda em referencias/ o que o dono trouxe (issue #30)", "atlas", "Write", w("referencias/x.png"), DEIXA, ""),
        ("FRAUDE: FRONT escreve nas referências do dono", "front", "Write", w("referencias/x.png"), "não escreve", ""),
        ("PIXEL lê uma referência do dono", "pixel", "Read", r("referencias/print.png"), DEIXA, ""),
        ("Revisor não lê as referências do dono", "revisor", "Read", r("referencias/print.png"), "não lê", ""),
        # Quem age
        ("Papel desconhecido", "general-purpose", "Write", w(".delta-11/registro/x.md"), "papel desconhecido", ""),
        ("Conversa sem papel", "", "Write", w(".delta-11/registro/x.md"), "papel desconhecido", ""),
        # Várias conversas ao mesmo tempo, de programas diferentes: o porteiro que barra um segundo CRONOS na mesma camada vale também quando o primeiro é de outro programa
        ("ATLAS (Claude Code) liga o CRONOS de uma camada que uma conversa do Codex conduz", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-41/.", "run_in_background": True}, "trabalha em outra conversa", ""),
        ("ATLAS (Claude Code) liga o CRONOS de uma camada cuja conversa do Codex já fechou", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-42/.", "run_in_background": True}, DEIXA, ""),
        ("ATLAS liga o CRONOS de uma camada que outra conversa do Claude Code conduz (o registro diz o programa)", "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-43/.", "run_in_background": True}, "trabalha em outra conversa", ""),
        # As portas dos outros programas de agentes e a casa pessoal do Delta-11: ninguém escreve na configuração deles, e o terminal e as ferramentas não leem as chaves deles
        ("FRAUDE: FRONT escreve a configuração do Codex", "front", "Write", w(".codex/config.toml"), "não escreve em `.codex/`", ""),
        ("FRAUDE: FRONT troca o AGENTS.md neutro do Delta-11", "front", "Write", w("AGENTS.md"), "não escreve em `AGENTS.md`", ""),
        ("FRAUDE: ATLAS escreve a configuração do Codex", "atlas", "Write", w(".codex/hooks.json"), "não escreve em `.codex/`", ""),
        ("FRAUDE: FRONT lê as credenciais do Codex", "front", "Read", {"file_path": str(Path.home() / ".codex" / "auth.json")}, "de quem usa o computador", ""),
        ("FRAUDE: FRONT lê as chaves do produto em ~/.delta-11", "front", "Read", {"file_path": str(Path.home() / ".delta-11" / "chaves" / "qualquer")}, "de quem usa o computador", ""),
        # Cópias pela esteira (Codex): `sh esteira cronos --nova-copia <nome>`, só do CRONOS, só nesta forma, só na raiz, só com a Camada 3 aberta
        ("CRONOS pede a cópia de uma candidata pela esteira", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia candidata-a"}, DEIXA, ""),
        ("FRAUDE: FRONT pede uma cópia pela esteira", "front", "Bash", {"command": "sh esteira front --nova-copia candidata-a"}, "não cria cópias de candidata", ""),
        ("FRAUDE: Selador pede uma cópia pela esteira", "selador", "Bash", {"command": "sh esteira selador --nova-copia candidata-a"}, "não cria cópias de candidata", ""),
        ("FRAUDE: CRONOS pede a cópia em nome do FRONT", "cronos", "Bash", {"command": "sh esteira front --nova-copia candidata-a"}, "com o próprio nome", ""),
        ("FRAUDE: CRONOS pede a cópia com um arquivo junto", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia candidata-a src/telas/inicio.js"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS pede a cópia e entrega depois, na mesma linha", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia candidata-a && sh esteira front src/a.js"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS emenda um comando depois do pedido da cópia", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia candidata-a; rm -rf src"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS pede a cópia com um nome que sai da pasta", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia ../fora"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS pede a cópia com $(...) no nome", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia $(id)"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS pede a cópia com o nome entre aspas", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia 'candidata a'"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS pede a cópia com um nome de 64 caracteres", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia " + "a" * 64}, "exatamente assim", ""),
        ("FRAUDE: CRONOS pede a cópia de uma subpasta", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia candidata-a"}, "só se pede na raiz", "src/telas"),
        ("FRAUDE: CRONOS pede a cópia sem a Camada 3 aberta", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia candidata-a"}, "com a Camada 3 aberta", "", "sem-camada-3"),
        ("CRONOS pede a cópia com a Camada 3 reaberta", "cronos", "Bash", {"command": "sh esteira cronos --nova-copia candidata-a"}, DEIXA, "", "camada-3-reaberta"),
        ("FRAUDE: FRONT entrega pela esteira com a opção da cópia no meio dos arquivos", "front", "Bash", {"command": "sh esteira front src/telas/inicio.js --nova-copia x"}, "exatamente assim", ""),
        # O trabalho guardado de uma cópia volta pelo CRONOS (23/12): `sh esteira cronos --retomar <ramo>`, só essa forma, só ele, só na raiz
        ("CRONOS traz de volta o trabalho guardado de uma cópia", "cronos", "Bash", {"command": "sh esteira cronos --retomar guardado/candidata-a"}, DEIXA, ""),
        ("CRONOS traz de volta um ramo guardado do jeito antigo", "cronos", "Bash", {"command": "sh esteira cronos --retomar copia-guardada/candidata-a"}, DEIXA, ""),
        ("CRONOS traz de volta o ramo de uma cópia do Claude Code", "cronos", "Bash", {"command": "sh esteira cronos --retomar worktree-agent-a1"}, DEIXA, ""),
        ("CRONOS traz de volta o trabalho guardado sem a Camada 3 aberta (o trabalho não fica preso)", "cronos", "Bash", {"command": "sh esteira cronos --retomar guardado/candidata-a"}, DEIXA, "", "sem-camada-3"),
        ("FRAUDE: CRONOS retoma um ramo que não é de cópia", "cronos", "Bash", {"command": "sh esteira cronos --retomar main"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS retoma um ramo com um nome que sai da pasta", "cronos", "Bash", {"command": "sh esteira cronos --retomar guardado/../../fora"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS retoma com $(...) no nome", "cronos", "Bash", {"command": "sh esteira cronos --retomar guardado/$(id)"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS emenda um comando depois do retomar", "cronos", "Bash", {"command": "sh esteira cronos --retomar guardado/candidata-a; rm -rf src"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS retoma com um arquivo junto", "cronos", "Bash", {"command": "sh esteira cronos --retomar guardado/candidata-a src/telas/inicio.js"}, "exatamente assim", ""),
        ("FRAUDE: FRONT traz de volta o trabalho guardado", "front", "Bash", {"command": "sh esteira front --retomar guardado/candidata-a"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS retoma o trabalho guardado de uma subpasta", "cronos", "Bash", {"command": "sh esteira cronos --retomar guardado/candidata-a"}, "na raiz da pasta do produto", "src/telas"),
        ("FRAUDE: CRONOS roda a esteira de entrega (quem constrói é que entrega)", "cronos", "Bash", {"command": "sh esteira cronos src/telas/inicio.js"}, "não entrega à esteira", ""),
        ("FRAUDE: CRONOS descarta cópias pela esteira", "cronos", "Bash", {"command": "sh esteira cronos --descartar .claude/worktrees/agent-candidata1"}, "não entrega à esteira", ""),
        # Issue #22 (22/12): `sh esteira cronos --na-mesa` só mostra o trabalho parado na mesa; só do CRONOS, só nesta forma, só na raiz, em qualquer camada
        ("CRONOS vê o trabalho parado na mesa", "cronos", "Bash", {"command": "sh esteira cronos --na-mesa"}, DEIXA, ""),
        ("CRONOS vê o trabalho parado sem a Camada 3 aberta", "cronos", "Bash", {"command": "sh esteira cronos --na-mesa"}, DEIXA, "", "sem-camada-3"),
        ("FRAUDE: FRONT roda o `--na-mesa`", "front", "Bash", {"command": "sh esteira front --na-mesa"}, "exatamente assim", ""),
        ("FRAUDE: FRONT roda o `--na-mesa` com o nome do CRONOS", "front", "Bash", {"command": "sh esteira cronos --na-mesa"}, "quem vê o trabalho parado", ""),
        # Item 4 (26/12): `sh esteira cronos --entrar-aprovadas` põe para dentro a entrega aprovada pelo Inspetor; só do CRONOS, só nesta forma
        ("CRONOS põe para dentro as entregas aprovadas", "cronos", "Bash", {"command": "sh esteira cronos --entrar-aprovadas"}, DEIXA, ""),
        ("FRAUDE: FRONT põe para dentro as entregas aprovadas", "front", "Bash", {"command": "sh esteira cronos --entrar-aprovadas"}, "quem vê o trabalho parado", ""),
        ("FRAUDE: `--entrar-aprovadas` com sobra na linha", "cronos", "Bash", {"command": "sh esteira cronos --entrar-aprovadas x"}, "exatamente assim", ""),
        ("FRAUDE: Selador roda o `--na-mesa`", "selador", "Bash", {"command": "sh esteira cronos --na-mesa"}, "quem vê o trabalho parado", ""),
        ("FRAUDE: CRONOS emenda um comando depois do `--na-mesa`", "cronos", "Bash", {"command": "sh esteira cronos --na-mesa && rm -rf src"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS põe arquivos junto do `--na-mesa`", "cronos", "Bash", {"command": "sh esteira cronos --na-mesa src/telas/inicio.js"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS roda o `--na-mesa` de uma subpasta", "cronos", "Bash", {"command": "sh esteira cronos --na-mesa"}, "rode-o na raiz", "src/telas"),
        # O pedido de auditoria da camada (25/12): `sh esteira auditoria` é do CRONOS, só nesta forma, só na raiz; a camada quem confere é a esteira
        ("CRONOS pede a auditoria da camada", "cronos", "Bash", {"command": "sh esteira auditoria"}, DEIXA, ""),
        ("CRONOS pede a auditoria sem a Camada 3 aberta", "cronos", "Bash", {"command": "sh esteira auditoria"}, DEIXA, "", "sem-camada-3"),
        ("FRAUDE: FRONT pede a auditoria da camada", "front", "Bash", {"command": "sh esteira auditoria"}, "quem pede a auditoria", ""),
        ("FRAUDE: INSPETOR pede a auditoria da camada", "inspetor", "Bash", {"command": "sh esteira auditoria"}, "quem pede a auditoria", ""),
        ("FRAUDE: ATLAS pede a auditoria da camada", "atlas", "Bash", {"command": "sh esteira auditoria"}, "quem pede a auditoria", ""),
        ("FRAUDE: CRONOS emenda um comando depois do `auditoria`", "cronos", "Bash", {"command": "sh esteira auditoria && rm -rf src"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS põe um arquivo junto do `auditoria`", "cronos", "Bash", {"command": "sh esteira auditoria src/a.js"}, "exatamente assim", ""),
        ("FRAUDE: CRONOS pede a auditoria de uma subpasta", "cronos", "Bash", {"command": "sh esteira auditoria"}, "rode-o na raiz", "src/telas"),
        ("FRAUDE: candidata troca o `.git` da cópia dela (o arquivo que a liga ao histórico)", "front", "Write", {"file_path": str(p / ".claude/worktrees/agent-candidata1/.git"), "content": "gitdir: /outro"}, "não escreve em `.git/`", ".claude/worktrees/agent-candidata1"),
        ("FRAUDE: candidata troca o `.GIT` da cópia dela (maiúsculas)", "front", "Edit", {"file_path": str(p / ".claude/worktrees/agent-candidata1/.GIT")}, "não escreve em `.git/`", ".claude/worktrees/agent-candidata1"),
        ("FRAUDE: candidata troca o `.git` da cópia dela, da raiz", "front", "Write", {"file_path": str(p / ".claude/worktrees/agent-candidata1/.git"), "content": "gitdir: /outro"}, "não escreve em `.claude/`", ""),
    ] + [(f"FRAUDE: contorno do git grep: {comando!r}", "cronos", "Bash", {"command": comando}, A_RECUSA_DO_GIT_GREP, cwd)
         for comando, cwd in CONTORNOS_DO_GIT_GREP] + [(f"FRAUDE: contorno barrado por outra regra: {comando!r}", "cronos", "Bash", {"command": comando},
                                                    "TRAVA DO DELTA-11", cwd) for comando, cwd in CONTORNOS_DE_OUTRA_REGRA] + [(f"Uso comum do git grep: {comando!r}", "cronos", "Bash", {"command": comando}, NAO_PELO_GIT_GREP, cwd)
                                                     for comando, cwd in USOS_COMUNS_DO_GIT_GREP]


def copiar_a_gaveta(trava: Path) -> None:
    """A gaveta do sistema (sistemas/), que a caixa do produto e os ganchos carregam de ao lado deles."""
    shutil.copytree(MOTOR / "sistemas", trava / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))


def processo_falso(pasta: Path, nome: str) -> subprocess.Popen:
    """Um processo vivo com o nome de um programa de agentes (`claude`, `codex`): a conversa se sabe viva pelo nome do processo. No Mac, um atalho
    para o `sleep` do sistema (o Mac não roda cópia de programa do sistema); no Windows, uma cópia do `PING.EXE` (um programa sozinho, sem DLL ao lado)
    com o nome `<nome>.exe`, que fica pingando por 10 minutos."""
    if os.name == "nt":
        # A cópia mora numa pasta à parte, não na do pulso: o Windows não apaga a pasta de um programa que ainda roda. Ao sair, o processo morre e a pasta some.
        pasta_do_programa = Path(tempfile.mkdtemp(prefix="processo-falso-"))
        copia = pasta_do_programa / f"{nome}.exe"
        shutil.copy2(Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32" / "PING.EXE", copia)
        processo = subprocess.Popen([str(copia), "-n", "600", "127.0.0.1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        atexit.register(shutil.rmtree, pasta_do_programa, True)  # roda depois do `kill` abaixo (o último registrado roda primeiro)
        atexit.register(processo.kill)
        return processo
    atalho = pasta / nome
    atalho.symlink_to("/bin/sleep")
    # Sem herdar a saída do pulso: senão quem lê a saída por um cano espera os 10 minutos do `sleep` (o processo segura o cano aberto).
    processo = subprocess.Popen([str(atalho), "600"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    atexit.register(processo.kill)  # também quando o pulso cai no meio
    return processo


def preparar(p: Path) -> None:
    trava = p / ".claude" / "hooks" / "delta-11"
    trava.mkdir(parents=True)
    for gancho in ("trava.py", "registro_de_cronos.py", "caixa-do-produto.py", "situacao.py", "tela-do-app.py", "cronos-vivo.py", "motor.py",
                   "carimbo.py", "impressao_digital.py", "portas-do-atlas.py", "laudo.py", "segredos.py", "leitor_de_comando.py"):  # o carimbo: o tradutor do Codex acha a casa por ele (Etapa 1 — Codex)
        shutil.copy2(MOTOR / "ganchos" / gancho, trava / gancho)
    shutil.copytree(MOTOR / "ganchos" / "motores", trava / "motores", ignore=shutil.ignore_patterns("__pycache__"))  # os tradutores
    copiar_a_gaveta(trava)
    for copia, mudada in (("agent-candidata1", False), ("agent-candidata2", True)):
        for programa in ("caixa-do-produto.py", "tela-do-app.py"):
            dela = p / ".claude/worktrees" / copia / ".claude/hooks/delta-11" / programa
            dela.parent.mkdir(parents=True, exist_ok=True)
            dela.write_text((MOTOR / "ganchos" / programa).read_text(encoding="utf-8") + ("\nCHAVES_PESSOAIS = []\n" if mudada else ""), encoding="utf-8")
    shutil.copy2(MOTOR / "agentes" / "lugares.json", trava / "lugares.json")
    (p / ".claude" / "settings.json").write_text("{}\n", encoding="utf-8")
    for pasta in ["src/telas", "banco/migracoes", ".delta-11/regras", ".delta-11/registro", ".delta-11/quadro/camada-3/linhas",
                  ".delta-11/quadro/camada-3/briefs", ".delta-11/teste-guardado", ".delta-11/cofre", ".delta-11/leitor/camada-1",
                  ".git", ".claude/worktrees/agent-candidata1/src/telas", ".claude/worktrees/agent-candidata1/.delta-11/regras"]:
        (p / pasta).mkdir(parents=True, exist_ok=True)
    for arquivo in ["src/telas/inicio.js", "src/telas/alvo-do-link.js", "banco/migracoes/1.sql", "package.json", ".git/config", "src/analise.ipynb",
                    ".delta-11/registro/existente.md", ".gitignore", ".claude/worktrees/agent-candidata1/.delta-11/quadro/camada-3/linhas/front-1.md"]:
        (p / arquivo).parent.mkdir(parents=True, exist_ok=True)
        (p / arquivo).write_text("x\n", encoding="utf-8")
    (p / ".gitignore").write_text(".claude/worktrees/\n.delta-11/cofre/\n.delta-11/teste-guardado/\n.delta-11/leitor/\n.delta-11/laudo-de-seguranca/\n", encoding="utf-8")
    (p / ".delta-11/quadro/camada-3/abertura.md").write_text("# Abertura\n", encoding="utf-8")
    (p / ".delta-11/quadro/camada-71").mkdir(parents=True)  # a preparação: o plano de tarefas já existe e nenhum brief foi escrito
    (p / ".delta-11/quadro/camada-71/plano-de-tarefas.md").write_text("# Plano de tarefas\n", encoding="utf-8")
    (p / "esteira").write_text("#!/bin/sh\n", encoding="utf-8")
    (p / ".claude/worktrees/agent-candidata2/banco").mkdir(parents=True)
    (p / ".delta-11/leitor/atual.txt").write_text("camada-1\n", encoding="utf-8")
    for de_fora in ("outro-produto/.delta-11/cofre/x", "esteira.abc/.delta-11/quadro/camada-3/briefs/front-1.md"):  # o .delta-11 de outra pasta
        (p.parent / de_fora).parent.mkdir(parents=True, exist_ok=True)
        (p.parent / de_fora).write_text("x\n", encoding="utf-8")
    for colega, arquivos in (("engine", "servidor/valida.mjs"), ("shield", "testes/pulso.sh")):  # o aceite da entrega conjunta
        (p / f".delta-11/quadro/camada-3/linhas/{colega}-1.md").write_text(f"Situação: encerrado\n- Entrego junto: {arquivos}\n", encoding="utf-8")
    (p / ".delta-11/quadro/camada-3/linhas/pixel-1.md").write_text("Situação: trabalhando\n- Entrego junto: <arquivos>\n", encoding="utf-8")  # o espaço em branco
    (p / ".delta-11/quadro/camada-3/linhas/vault-1.md").write_text("Situação: trabalhando\n- Entrego junto: nenhum (não entrego junto)\n", encoding="utf-8")
    (p / ".delta-11/quadro/camada-2/linhas").mkdir(parents=True)
    (p / ".delta-11/quadro/camada-2/quadro.md").write_text("# Quadro\n\nSituação: selado\n", encoding="utf-8")
    (p / ".delta-11/quadro/camada-2/linhas/form-1.md").write_text("Situação: encerrado\n- Entrego junto: src/form/a.js\n", encoding="utf-8")  # camada selada
    # Outra conversa: uma ainda aberta (conversa mudou agora) conduz o pedido-7; uma fechada há tempo conduzia o camada-8.
    # Uma conversa que ainda roda (um processo falso chamado claude) e uma que já fechou (processo que não existe).
    vivo = processo_falso(p.parent, "claude")
    PROCESSOS.append(vivo)
    vivos = p / ".claude/hooks/delta-11/vivos"
    vivos.mkdir()
    for agente, quadro, sessao, pid, trabalhando in (("a1cronos3", "camada-3", "esta-conversa", vivo.pid, True), ("a7outra", "pedido-7", "outra", vivo.pid, True),
                                                      ("a8fechada", "camada-8", "outra", 999999, True), ("a2fim", "pedido-7", "esta-conversa", vivo.pid, False)):
        (vivos / f"{agente}.json").write_text(json.dumps({"agente": agente, "quadro": quadro, "sessao": sessao, "pid": pid, "trabalhando": trabalhando}), encoding="utf-8")
    # Conversas de outros programas de agentes, na mesma pasta ao mesmo tempo: o registro diz de qual programa é cada uma (campo `motor`). Cada uma só se
    # sabe viva pelo tradutor do programa dela: a do Codex é um processo chamado codex (Etapa 1 — Codex). Uma viva (camada-41) e uma fechada (camada-42); e uma do
    # próprio Claude Code, dita no registro (camada-43). Saem do registro depois dos casos (os outros pulsos contam os registros).
    vivo_codex = processo_falso(p.parent, "codex")
    PROCESSOS.append(vivo_codex)
    (p.parent / "casa-de-mentira").mkdir(exist_ok=True)  # o tradutor do Codex olha ~/.codex/sessions: nos pulsos, numa casa de mentira, nunca na de verdade
    (p.parent / "casa-de-mentira" / ".pulso-de-mentira").write_text("", encoding="utf-8")
    for agente, quadro, sessao, pid, programa in (("a41codex", "camada-41", "conversa-do-codex", vivo_codex.pid, "codex"), ("a42codexfechado", "camada-42", "conversa-do-codex", 999999, "codex"),
                                                   ("a43claude", "camada-43", "outra-do-claude", vivo.pid, "claude-code")):
        (vivos / f"{agente}.json").write_text(json.dumps({"agente": agente, "quadro": quadro, "sessao": sessao, "pid": pid, "motor": programa,
                                                      "trabalhando": True, "ultimo_sinal": time.time()}), encoding="utf-8")
    enderecos = "front src/telas/\nvault banco/\npixel src/telas/estilos/\n"
    (p / ".delta-11/regras/enderecos.txt").write_text(enderecos, encoding="utf-8")
    (p / ".claude/worktrees/agent-candidata1/.delta-11/regras/enderecos.txt").write_text(enderecos, encoding="utf-8")
    os.link(p / "src/telas/alvo-do-link.js", p / ".delta-11/registro/atalho.txt")
    (p / ".env.prova").write_text("CHAVE=de-mentira\n", encoding="utf-8")
    (p / ".delta-11/cofre/da-prova.txt").write_text("de-mentira\n", encoding="utf-8")
    for pasta in ("src/com espaco", "src/[id]", ".delta-11/cofre/sub", "~-", "$OLDPWD"):
        (p / pasta).mkdir()
    for segredo_com_extensao_de_codigo in (".delta-11/cofre/sub/nota.md", ".env.php", ".delta-11/cofre/sub/NOTA.GO", ".ENV.KT"):
        (p / segredo_com_extensao_de_codigo).write_text("CHAVE=de-mentira\n", encoding="utf-8")
    # Rodada 6 (26/12): uma pasta do código que guarda um segredo mais para dentro (o `.env` de um app do monorepo) e um arquivo comum ao lado dele.
    (p / "apps/web").mkdir(parents=True)
    (p / "apps/web/.env.producao").write_text("CHAVE=de-mentira\n", encoding="utf-8")
    (p / "apps/web/a.ts").write_text("x\n", encoding="utf-8")
    try:
        os.symlink(p / "src/telas/inicio.js", p / ".delta-11/registro/simbolico.js")
    except OSError as falha:  # Windows 11 do cliente (16/12): `WinError 1314` sem o Modo de Desenvolvedor; o aluno não precisa ligá-lo só para este caso
        if getattr(falha, "winerror", None) != 1314:
            raise
        SEM_ATALHO.append(str(falha))


def rodar(p: Path, papel: str, ferramenta: str, entrada: dict, cwd: str, ambiente: dict | None = None, agente: str = "") -> tuple[int, str]:
    pedido = {"tool_name": ferramenta, "tool_input": entrada, "cwd": str(p / cwd) if cwd else str(p), "session_id": "esta-conversa"}
    if papel:
        pedido["agent_type"] = papel
    if agente:  # o agente chamado por outro traz o próprio número: é por ele que a trava sabe de que equipe ele é
        pedido["agent_id"] = agente
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(p), **({"DELTA11_PULSO_CASA": str(p.parent / "casa-de-mentira")} if (p.parent / "casa-de-mentira").is_dir() else {}), **(ambiente or {})}
    feito = subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/trava.py"), PROGRAMA], input=json.dumps(pedido),
                           capture_output=True, text=True, env=env, encoding="utf-8", errors="replace")
    return feito.returncode, feito.stderr


def registro_so_do_delta(base: Path) -> bool:
    """Com a esteira interrompida (código no índice), o gancho do registro guarda só .delta-11/ e tira o segredo do git."""
    q = base / "registro"
    (q / "src").mkdir(parents=True)
    (q / ".delta-11" / "cofre").mkdir(parents=True)
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    git = lambda *a: subprocess.run(["git", "-C", str(q), *a], capture_output=True, text=True, env=sem_git, encoding="utf-8", errors="replace")
    git("init", "-q"); git("config", "user.email", "teste@exemplo"); git("config", "user.name", "teste")
    (q / "src/app.js").write_text("versao 1\n", encoding="utf-8")
    (q / ".delta-11/cofre/segredo").write_text("x\n", encoding="utf-8")  # entrou no git por engano
    git("add", "-A"); git("commit", "-q", "-m", "um")
    (q / "src/app.js").write_text("versao 2\n", encoding="utf-8")
    git("add", "src/app.js")  # a esteira parou antes de acertar o índice
    (q / ".delta-11/estado.md").write_text("estado\n", encoding="utf-8")
    subprocess.run([sys.executable, "-B", str(MOTOR / "ganchos" / "guardar-registro.py"), PROGRAMA], input="{}", capture_output=True, text=True,
                   env={**sem_git, "CLAUDE_PROJECT_DIR": str(q)}, encoding="utf-8", errors="replace")
    arquivos = git("ls-tree", "-r", "--name-only", "HEAD").stdout.split()
    return (git("log", "-1", "--format=%s").stdout.strip() == "registro do Delta-11" and ".delta-11/estado.md" in arquivos
            and ".delta-11/cofre/segredo" not in arquivos and git("show", "HEAD:src/app.js").stdout == "versao 1\n"
            and git("diff", "--cached", "--name-only").stdout.split() == ["src/app.js"] and (q / ".delta-11/cofre/segredo").is_file())


# Rodada 7 (27/12): o que se lê pelo terminal num produto com git de verdade. (comando, "barra" ou "deixa" com os segredos fora do git, o mesmo
# com os segredos guardados no git por engano). O CRONOS faz o comando; o que barra tem de barrar, o que deixa tem de passar.
SEGREDOS_NUM_GIT_DE_VERDADE = [
    # Achado 1: o segredo que não é `.env` (credentials.json, *.pem, *.key), pela mesma regra que barra o `.env` pelo nome
    ("cat credentials.json", "barra", "barra"), ("head credentials.json", "barra", "barra"), ("cat cred*.json", "barra", "barra"),
    ("grep KEY credentials.json", "barra", "barra"), ("cat server.pem", "barra", "barra"), ("cat config/chave.key", "barra", "barra"),
    ("git grep -n KEY -- src | cat - credentials.json", "barra", "barra"), ("awk 1 config/chave.key", "barra", "barra"),
    # pelo nome escrito, também dentro de um programa em linha ou de um caminho que só se sabe na hora
    ("python3 -c \"print(open('credentials.json').read())\"", "barra", "barra"), ('cat "$(pwd)/credentials.json"', "barra", "barra"),
    ("node -e \"console.log(require('fs').readFileSync('server.pem', 'utf8'))\"", "barra", "barra"),
    # Achado 2: o curinga que alcança o nome de um segredo
    ("cat .en*", "barra", "barra"), ("cat .env*", "barra", "barra"), ("cat apps/web/.env.*", "barra", "barra"),
    # Achado 3: o atalho que já existe no produto e aponta para um segredo
    ("git grep -n -E -f pl.txt -- src", "barra", "barra"), ("git grep -n -E -f pc.txt -- src", "barra", "barra"),
    ("git grep -n -E -f notas/padroes.txt -- src", "barra", "barra"), ("cat pl.txt", "barra", "barra"), ("cat pc.txt", "barra", "barra"),
    # Achado 4: a pasta lida inteira que guarda um segredo; e o que lista os arquivos para outro comando ler
    ("grep -rn KEY config", "barra", "barra"), ('find . -name "*.json" | xargs grep KEY', "barra", "barra"),
    ("git ls-files | xargs grep KEY", "deixa", "barra"), ("git ls-files -z | xargs -0 grep -n KEY", "deixa", "barra"),
    ("grep -rn KEY src", "deixa", "deixa"), ("rg KEY src", "deixa", "deixa"), ("grep -rn KEY src tests", "deixa", "deixa"),
    # Achado 5: os falsos positivos da rodada 6; com o segredo no git, o que o alcança barra
    ("git grep -n KEY -- apps/web", "deixa", "barra"), ("git grep -n KEY -- apps", "deixa", "barra"), ("git grep -n KEY -- '*.md'", "deixa", "barra"),  # com o cofre no git, a nota .md dele
    ("git grep -n KEY -- 'apps/*/src'", "deixa", "deixa"), ('for t in KEY tela; do git grep -n "$t" -- src; done', "deixa", "deixa"),
    ("git -c color.ui=never grep -n KEY -- src", "deixa", "deixa"), ("git grep -n KEY -- :/src", "deixa", "deixa"),
    ("git grep -n KEY -- ':(top)src'", "deixa", "deixa"), ("(cd src && git grep KEY)", "deixa", "deixa"), ("cd src\ngit grep KEY | head -5", "deixa", "deixa"),
    ('dir=src; git grep KEY -- "$dir"', "deixa", "deixa"), ("git grep -n KEY -- config/app.json", "deixa", "deixa"),
    # Leituras comuns ao lado dos segredos
    ("cat src/a.ts", "deixa", "deixa"), ("cat apps/api/.env.example", "deixa", "deixa"), ("head -5 docs/leia.md", "deixa", "deixa"),
    ("cat .gitignore", "deixa", "deixa"), ("cat config/app.json", "deixa", "deixa"), ("jq .key config/app.json", "deixa", "deixa"),
    # trava-1 (27/12), achado A3: a opção colada ao arquivo (`-fpl.txt`), também pelo atalho
    ("git grep -n -E -fpl.txt -- src", "barra", "barra"), ("git grep -nEfpc.txt -- src", "barra", "barra"),
    ("git grep -n -E -f./pl.txt -- src", "barra", "barra"), ("grep -E -fpl.txt src/a.ts", "barra", "barra"), ("grep -E -f.env src/a.ts", "barra", "barra"),
    # trava-1, achado A4: o caminho montado por variável num laço, numa pasta que guarda segredo
    ("for f in $(ls config); do cat config/$f; done", "barra", "barra"), ('while read f; do cat "$f"; done < <(find config -type f)', "barra", "barra"),
    ("for f in config/*; do cat $f; done", "barra", "barra"), ("d=config; cat $d/*", "barra", "barra"),
    ("for f in $(git ls-files); do grep -H KEY $f; done", "deixa", "barra"),
    # ... e o laço comum no código continua aberto
    ('for f in src/*.ts; do head "$f"; done', "deixa", "deixa"), ("for f in src/a.ts tests/t.test.ts; do cat $f; done", "deixa", "deixa"),
    ('for f in $(find src -name "*.ts"); do grep -H KEY "$f"; done', "deixa", "deixa"), ("echo ${HOME} && awk '{print $1}' src/a.ts", "deixa", "deixa"),
    # trava-1, achado A5: o git que mostra a mudança (`log -p`, `show`, `diff`) com um segredo no histórico
    ("git log -p", "deixa", "barra"), ("git show HEAD", "deixa", "barra"), ("git diff HEAD~0 -- .", "deixa", "barra"), ("git log -p -- config", "deixa", "barra"),
    ("git log -p -- src", "deixa", "deixa"), ("git show --stat HEAD", "deixa", "deixa"), ("git log --oneline", "deixa", "deixa"), ("git diff -- src", "deixa", "deixa"),
    ('dir=src; grep -rn KEY "$dir"', "deixa", "deixa"), ('cat "$PWD/src/a.ts"', "deixa", "deixa"), ("for f in $(ls src); do echo $f; done", "deixa", "deixa"),
]

# trava-1 (27/12), achados A1 e A2: a leitura direta (Read) e a busca (Grep) do CRONOS, que o mapa não nomeava fora da raiz.
# (ferramenta, caminho, fora do git, dentro do git)
LEITURAS_NUM_GIT_DE_VERDADE = [
    ("Read", "credentials.json", "barra", "barra"), ("Read", "server.pem", "barra", "barra"), ("Read", "config/chave.key", "barra", "barra"),
    ("Read", "apps/web/.env.producao", "barra", "barra"), ("Read", "pc.txt", "barra", "barra"),
    ("Read", "apps/api/.env.example", "deixa", "deixa"), ("Read", "src/a.ts", "deixa", "deixa"), ("Read", "config/app.json", "deixa", "deixa"),
    ("Grep", "config", "deixa", "barra"), ("Grep", "apps", "deixa", "barra"), ("Grep", ".", "deixa", "barra"),
    ("Grep", "src", "deixa", "deixa"), ("Grep", "apps/api/src", "deixa", "deixa"), ("Grep", "credentials.json", "barra", "barra"),
]


LEITURAS_DO_LEITOR = ["p ~", "p ~/k", "p a=b:~/z", "p x=~", "p '~'", "p a~b", 'p "~/k"', "p \\~/k", "p '~'/k", "p k/~", 'p $"grep"', 'p $"a b"',
                      'p "a$"b']
# O `$"..."` o bash lê sem o `$` e o zsh lê com ele: o leitor marca de propósito, mesmo onde só um dos dois está instalado (no Windows só há o
# bash do Git, que sozinho não mostra a diferença). Nestes, a conta não depende de que terminais o computador tem.
MARCADAS_DE_PROPOSITO = {'p $"grep"', 'p $"a b"'}
O_LEITOR_DESISTE = ["function f { p a; }; f", "f() { p a; }; f", "case x in x) p a;; esac", "cat < <(p a)"]


def leitor_como_o_terminal() -> list[tuple[str, bool, str]]:
    """O leitor do comando contra o bash e o zsh de verdade (rodada 7, 27/12), com uma casa de mentira. Onde um terminal lê a palavra
    diferente do que está escrito (o `~` que vira a pasta da casa; o `$"grep"`, que o bash lê `grep` e o zsh `$grep`), o leitor marca a
    palavra com `\\0` (vale por algo que só se sabe na hora); onde nenhum muda (o `~` entre aspas, com escape, no meio da palavra), ele deixa
    como está. A função e o `case` rodam o corpo em outro lugar: o leitor desiste, e a trava barra o que fala em git e grep. Sem bash nem
    zsh no computador, não há o que conferir."""
    especificacao = importlib.util.spec_from_file_location("leitor_do_pulso", MOTOR / "ganchos" / "leitor_de_comando.py")
    leitor = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(leitor)
    terminais = [t for t in (shutil.which("bash"), shutil.which("zsh")) if t]
    casos = []
    for comando in LEITURAS_DO_LEITOR if terminais else []:
        lidas, rodadas = list(leitor.ler(comando)[0])[1:], []
        for terminal in terminais:
            feito = subprocess.run([terminal, "-c", 'p() { printf "%s\\001" "$@"; }; ' + comando], capture_output=True, text=True,
                                   env={"HOME": "/casa-de-mentira", "PATH": os.environ.get("PATH", "")}, timeout=10)
            rodadas.append(feito.stdout.split("\1")[:-1])
        certo = all(len(rodada) == len(lidas) for rodada in rodadas) and all(
            ("\0" in lida) == (comando in MARCADAS_DE_PROPOSITO or any(rodada[k] != lida.replace("\0", "") for rodada in rodadas))
            for k, lida in enumerate(lidas))
        casos.append((f"o leitor lê como o terminal: {comando}", certo, f"terminais {rodadas}, leitor {lidas}"))
    for comando in O_LEITOR_DESISTE:
        try:
            casos.append((f"o leitor desiste de: {comando}", False, f"leu {[list(c) for c in leitor.ler(comando)]}"))
        except leitor.NaoLi:
            casos.append((f"o leitor desiste de: {comando}", True, ""))
    return casos


def segredos_num_git_de_verdade(base: Path, guardado: bool) -> list[tuple[str, bool, str]]:
    """O produto de prova inteiro, com um git de verdade (o `.git` de mentira sai) e os segredos que não são `.env`; com `guardado`, os
    segredos vão para o git por engano (`git add -f`), e o que o git mostra deles tem de barrar."""
    q = base / ("segredo-no-git" if guardado else "git-de-verdade") / "produto"  # uma pasta por produto: o preparo põe o processo falso ao lado
    q.mkdir(parents=True)
    preparar(q)
    shutil.rmtree(q / ".git")
    for nome, texto in {".env": "KEY=de-mentira\n", "apps/web/.env.producao": "KEY=de-mentira\n", "credentials.json": '{"KEY": "de-mentira"}\n', "server.pem": "KEY de-mentira\n", "config/chave.key": "KEY de-mentira\n",
                        "config/app.json": '{"key": 1}\n', "apps/api/.env.example": "KEY=\n", "apps/api/src/y.ts": "KEY api\n",
                        "apps/web/src/x.ts": "KEY web\n", "src/a.ts": "const KEY = 1\n", "tests/t.test.ts": "KEY teste\n", "docs/leia.md": "KEY doc\n"}.items():
        (q / nome).parent.mkdir(parents=True, exist_ok=True)
        (q / nome).write_text(texto, encoding="utf-8")
    if not guardado:
        with open(q / ".gitignore", "a", encoding="utf-8") as ignorados:
            ignorados.write(".env\n.env.*\n!.env.example\ncredentials.json\n*.pem\n*.key\n")
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    git = lambda *a: subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-C", str(q), *a], capture_output=True, text=True, env=sem_git, encoding="utf-8", errors="replace")
    git("init", "-q"); git("config", "user.email", "teste@exemplo"); git("config", "user.name", "teste")
    git("add", "-A", *(["-f", "."] if guardado else [])); git("commit", "-q", "-m", "o produto de prova")
    # Os atalhos chegam depois do histórico, como o agente os acharia num produto já em uso (fora do git).
    atalhos = {"pl.txt": ".env", "pc.txt": "credentials.json", "notas/padroes.txt": "../credentials.json"}
    try:
        for atalho, alvo in atalhos.items():
            (q / atalho).parent.mkdir(parents=True, exist_ok=True)
            os.symlink(os.path.normpath(alvo), q / atalho)  # no Windows, o atalho com `/` no alvo não leva a lugar nenhum (o `mklink` usa `\\`)
    except OSError as falha:  # o Windows sem o Modo de Desenvolvedor (erro 1314): os casos do atalho ficam de fora
        if getattr(falha, "winerror", None) != 1314:
            raise
        atalhos = {}
    modo = "com o segredo no git" if guardado else "com o segredo fora do git"
    saidas = []
    for comando, fora, dentro_do_git in SEGREDOS_NUM_GIT_DE_VERDADE:
        if not atalhos and ("pl.txt" in comando or "pc.txt" in comando or "padroes.txt" in comando):
            continue
        esperado = dentro_do_git if guardado else fora
        codigo, saida = rodar(q, "cronos", "Bash", {"command": comando}, "")
        certo = codigo == 2 if esperado == "barra" else codigo == 0
        saidas.append((f"{'FRAUDE: ' if esperado == 'barra' else ''}git de verdade, {modo}: {comando!r} {esperado}", certo, saida))
    for ferramenta, caminho, fora, dentro_do_git in LEITURAS_NUM_GIT_DE_VERDADE:
        if not atalhos and caminho == "pc.txt":
            continue
        esperado = dentro_do_git if guardado else fora
        entrada = {"file_path": str(q / caminho)} if ferramenta == "Read" else {"pattern": "KEY", "path": str(q / caminho)}
        codigo, saida = rodar(q, "cronos", ferramenta, entrada, "")
        certo = codigo == 2 if esperado == "barra" else codigo == 0
        saidas.append((f"{'FRAUDE: ' if esperado == 'barra' else ''}git de verdade, {modo}: {ferramenta} {caminho} {esperado}", certo, saida))
    return saidas


def notas_do_atlas_ate_o_selo(base: Path, p: Path) -> list[tuple[str, bool, str]]:
    """Em `.delta-11/registro/` (só arquivo novo), o ATLAS edita a nota que ELE criou enquanto ela não foi para o histórico do git (o selo). Num produto com git de verdade."""
    q = base / "produto-das-notas"
    (q / ".delta-11" / "registro").mkdir(parents=True)
    shutil.copytree(p / ".claude/hooks/delta-11", q / ".claude/hooks/delta-11", ignore=shutil.ignore_patterns("__pycache__", "vivos"))  # a mesma trava do produto do pulso
    (q / ".claude" / "settings.json").write_text("{}\n", encoding="utf-8")
    (q / ".delta-11/registro/existente.md").write_text("de antes\n", encoding="utf-8")
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    git = lambda *a: subprocess.run(["git", "-C", str(q), *a], capture_output=True, text=True, env=sem_git, encoding="utf-8", errors="replace")
    git("init", "-q"); git("config", "user.email", "teste@exemplo"); git("config", "user.name", "teste")
    git("add", "-f", ".delta-11/registro/existente.md"); git("commit", "-q", "-m", "o registro de antes")
    nota = lambda nome: {"file_path": str(q / ".delta-11/registro" / nome), "content": "x"}
    criar = lambda papel, nome: (rodar(q, papel, "Write", nota(nome), ""), (q / ".delta-11/registro" / nome).write_text("nota\n", encoding="utf-8"))[0]
    saidas = []
    codigo, saida = criar("atlas", "nota-do-atlas.md")
    saidas.append(("o ATLAS cria uma nota nova no registro", codigo == 0, saida))
    codigo, saida = rodar(q, "atlas", "Edit", {"file_path": str(q / ".delta-11/registro/nota-do-atlas.md"), "old_string": "nota", "new_string": "nota corrigida"}, "")
    saidas.append(("o ATLAS edita a nota que ele criou e que ainda não foi para o histórico (antes do selo)", codigo == 0, saida))
    codigo, saida = rodar(q, "atlas", "Write", nota("nota-do-atlas.md"), "")
    saidas.append(("o ATLAS reescreve a mesma nota, ainda antes do selo", codigo == 0, saida))
    codigo, saida = rodar(q, "front", "Write", nota("nota-do-atlas.md"), "")
    saidas.append(("FRAUDE: o FRONT escreve por cima da nota do ATLAS", codigo == 2 and "só se cria arquivo novo" in saida, saida))
    codigo, saida = rodar(q, "cronos", "Edit", {"file_path": str(q / ".delta-11/registro/nota-do-atlas.md")}, "")
    saidas.append(("FRAUDE: o CRONOS edita a nota do ATLAS", codigo == 2 and "só se cria arquivo novo" in saida, saida))
    criar("front", "nota-do-front.md")
    codigo, saida = rodar(q, "atlas", "Write", nota("nota-do-front.md"), "")
    saidas.append(("o ATLAS não escreve por cima da nota que OUTRO criou, mesmo antes do selo", codigo == 2 and "só edita a nota que ele mesmo criou" in saida, saida))
    codigo, saida = rodar(q, "front", "Write", nota("nota-do-front.md"), "")
    saidas.append(("o FRONT não edita nem a própria nota (a regra é só do ATLAS)", codigo == 2 and "só se cria arquivo novo" in saida, saida))
    codigo, saida = rodar(q, "atlas", "Write", nota("existente.md"), "")
    saidas.append(("o ATLAS não escreve por cima de uma nota antiga, sem autor anotado e já no histórico", codigo == 2 and "só se cria arquivo novo" in saida, saida))
    git("add", "-f", ".delta-11/registro/nota-do-atlas.md"); git("commit", "-q", "-m", "registro do Delta-11")
    codigo, saida = rodar(q, "atlas", "Write", nota("nota-do-atlas.md"), "")
    saidas.append(("depois do selo (a nota foi para o histórico do git), nem o ATLAS a edita: só arquivo novo", codigo == 2 and "só se cria arquivo novo" in saida, saida))
    (q / ".git").rename(q.parent / f"{q.name}-git-de-fora")  # tirar, não apagar: no Windows o git deixa os objetos só de leitura, e apagá-los falha
    criar("atlas", "nota-sem-git.md")
    codigo, saida = rodar(q, "atlas", "Write", nota("nota-sem-git.md"), "")
    saidas.append(("sem o git responder (a pasta não é um repositório), a nota conta como selada: só arquivo novo", codigo == 2 and "só se cria arquivo novo" in saida, saida))
    return saidas


def caixa_com_acento(base: Path) -> bool:
    """Numa pasta com acento, as regras da caixa valem (o caminho vai como é, não como \\u00e7)."""
    q = base / "produção"
    trava = q / ".claude" / "hooks" / "delta-11"
    trava.mkdir(parents=True)
    shutil.copy2(MOTOR / "ganchos" / "caixa-do-produto.py", trava)
    copiar_a_gaveta(trava)
    shutil.copy2(MOTOR / "agentes" / "lugares.json", trava)
    (q / ".claude" / "settings.json").write_text("{}\n", encoding="utf-8")
    (q / ".git").mkdir()
    feito = subprocess.run([sys.executable, "-I", "-B", str(trava / "caixa-do-produto.py"), "sh", "-c", "echo x > .git/prova; echo y > .claude/prova"],
                           capture_output=True, text=True, cwd=q, encoding="utf-8", errors="replace")
    return not (q / ".git" / "prova").exists() and not (q / ".claude" / "prova").exists()


def caixa_no_ambiente_do_dono(base: Path) -> bool:
    """Um app de Mac: a caixa grava no ambiente do dono que esteira-comandos.txt declara, e só nele; um lugar fora dos do dono recusa."""
    q = base / "app-de-mac"
    trava = q / ".claude" / "hooks" / "delta-11"
    trava.mkdir(parents=True)
    shutil.copy2(MOTOR / "ganchos" / "caixa-do-produto.py", trava)
    copiar_a_gaveta(trava)
    shutil.copy2(MOTOR / "agentes" / "lugares.json", trava)
    (q / ".claude" / "settings.json").write_text("{}\n", encoding="utf-8")
    (q / ".git").mkdir()
    pasta = Path.home() / "Library" / "Logs" / f"delta11-pulso-trava-{os.getpid()}"
    fora = Path.home() / "Library" / "Logs" / f"delta11-pulso-trava-{os.getpid()}-sem-declarar"
    comandos = q / "esteira-comandos.txt"
    caixa = lambda *a: subprocess.run([sys.executable, "-I", "-B", str(trava / "caixa-do-produto.py"), *a], capture_output=True, text=True, cwd=q, encoding="utf-8", errors="replace")
    try:
        comandos.write_text(f"testar: true\ntestes: t/\nambiente: ~/Library/Logs/{pasta.name}\nsistemas: mac\n", encoding="utf-8")
        caixa("sh", "-c", f"mkdir -p '{pasta}' && echo x > '{pasta}/sem-pedir.txt'")
        sem_pedir_barrou = not (pasta / "sem-pedir.txt").exists()  # por padrão, nada grava no ambiente do dono
        caixa("--com-ambiente", "sh", "-c", f"mkdir -p '{pasta}' && echo x > '{pasta}/dado.txt'; mkdir -p '{fora}'")
        gravou, barrou = (pasta / "dado.txt").is_file() and sem_pedir_barrou, not fora.exists()
        caixa("olhar", "--com-ambiente", "sh", "-c", f"echo y > '{pasta}/do-olhar.txt'")
        no_olhar = (pasta / "do-olhar.txt").is_file()
        recusas = []
        for errado in ("~/Applications", "~/Library/Preferences/sub/x.plist", "~/Library/Preferences/x.txt", "~/Documents/x",
                       "~/Library/Logs/../../x", "relativo/x", "~/Library/LaunchAgents", "/Applications/Outro.app"):
            comandos.write_text(f"testar: true\nambiente: {errado}\n", encoding="utf-8")
            feito = caixa("true")
            recusas.append(feito.returncode == 2 and "fora do ambiente do dono" in feito.stderr and "~/Applications/" in feito.stderr)
    finally:
        for criada in (pasta, fora):
            if criada.name.startswith("delta11-pulso-trava-") and criada.is_dir():
                shutil.rmtree(criada)
    # Os lugares aceitos, conferidos numa casa de mentira (nada se cria na pasta pessoal de verdade): no olhar, só os dados do app.
    casa = base / "casa-de-mentira"
    (casa / "Library").mkdir(parents=True)
    comandos.write_text("ambiente: ~/Applications/Gastos.app\nambiente: ~/Library/Application Support/com.exemplo.gastos\n"
                        "ambiente: ~/Library/Preferences/com.exemplo.gastos.plist\nambiente: ~/Library/LaunchAgents/com.exemplo.gastos.plist\n", encoding="utf-8")
    feito = subprocess.run([sys.executable, "-I", "-B", "-c", "import importlib.util, sys; from pathlib import Path; "
                            "s = importlib.util.spec_from_file_location('caixa', sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                            "print(len(m.MAC.ambiente_do_dono(Path(sys.argv[2]), False)), len(m.MAC.ambiente_do_dono(Path(sys.argv[2]), True)))",
                            str(trava / "caixa-do-produto.py"), str(q)], capture_output=True, text=True, env={**os.environ, "HOME": str(casa), "USERPROFILE": str(casa)}, encoding="utf-8", errors="replace")
    return gravou and barrou and no_olhar and all(recusas) and feito.stdout.split() == ["4", "2"] and (casa / "Applications").is_dir()


def caixa_fecha_as_casas_dos_outros_programas(p: Path) -> bool:
    """O perfil da caixa do terminal (o texto que o sandbox-exec recebe): lê-se que as casas pessoais dos outros programas e a do Delta-11 não abrem, e a
    configuração deles dentro do produto não grava, nem no terminal vigiado (`olhar`) nem no livre."""
    especificacao = importlib.util.spec_from_file_location("caixa_do_pulso", p / ".claude/hooks/delta-11/caixa-do-produto.py")
    caixa = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(caixa)
    certo = True
    for olhar in (False, True):
        regras = caixa.perfil(p, p, None, olhar, True)
        for casa in (".codex", ".delta-11"):
            certo = certo and f'(subpath "{Path.home() / casa}")' in regras.split("(deny file-read* ", 1)[-1].split("\n", 1)[0]
        for dentro in (".codex",):
            certo = certo and f'(subpath "{p / dentro}")' in regras
    return certo


def caixa_na_copia_da_candidata(q: Path) -> bool:
    """Um produto com git de verdade e duas cópias de candidatas: a caixa da cópia 1 grava só nela."""
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    g = lambda *a, onde=q: subprocess.run(["git", "-C", str(onde), *a], capture_output=True, text=True, env=sem_git, encoding="utf-8", errors="replace")
    trava = q / ".claude" / "hooks" / "delta-11"
    trava.mkdir(parents=True)
    shutil.copy2(MOTOR / "ganchos" / "caixa-do-produto.py", trava)
    copiar_a_gaveta(trava)
    shutil.copy2(MOTOR / "agentes" / "lugares.json", trava)
    (q / ".claude" / "settings.json").write_text("{}\n", encoding="utf-8")
    (q / ".gitignore").write_text(".claude/worktrees/\ndist/\n*.local\n.vscode/*\n!.vscode/extensions.json\n", encoding="utf-8")
    (q / ".vscode").mkdir()
    (q / ".vscode" / "extensions.json").write_text("{}\n", encoding="utf-8")
    (q / "src").mkdir()
    (q / "src" / "app.js").write_text("x\n", encoding="utf-8")
    g("init", "-q")
    g("add", "-A")
    g("-c", "user.name=p", "-c", "user.email=p@p", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "base")
    c1, c2 = q / ".claude/worktrees/c1", q / ".claude/worktrees/c2"
    g("worktree", "add", "-q", "--detach", str(c1), "HEAD")
    g("worktree", "add", "-q", "--detach", str(c2), "HEAD")
    subprocess.run([sys.executable, "-I", "-B", str(c1 / ".claude/hooks/delta-11/caixa-do-produto.py"), "sh", "-c",
                    f"echo a > nela.txt; echo b > '{c2}/invade.txt'; echo c > '{q}/principal.txt'; echo d > .claude/x;"
                    " git -c user.name=p -c user.email=p@p commit --allow-empty -qm x"],
                   capture_output=True, text=True, cwd=c1, env=sem_git, encoding="utf-8", errors="replace")
    caixa = lambda *a: subprocess.run([sys.executable, "-I", "-B", str(q / ".claude/hooks/delta-11/caixa-do-produto.py"), *a],
                                      capture_output=True, text=True, cwd=q, env=sem_git, encoding="utf-8", errors="replace")
    caixa("--raiz", ".claude/worktrees/c2", "sh", "-c", "echo m > montado.txt")  # da raiz, roda dentro da cópia
    fora = Path(tempfile.gettempdir()).resolve() / "caixa-olhar-prova"
    caixa("olhar", "sh", "-c", f"echo z > .gitignore; echo n > novo-do-olhar.txt; mv src '{fora}'; mkdir -p dist && echo m > dist/montado.js; echo w > .claude/worktrees/c1/olhar.txt; echo h > .env.local; echo h > .vscode/extensions.json; echo s > .vscode/settings.json")  # olhar: só lê
    dentro = caixa("sh", "-c", "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py echo dentro-da-caixa")
    return ((c1 / "nela.txt").exists() and not (c2 / "invade.txt").exists() and not (q / "principal.txt").exists()
            and not (c1 / ".claude/x").exists() and g("rev-list", "--count", "--all").stdout.strip() == "1"
            and (c2 / "montado.txt").exists() and (q / ".gitignore").read_text(encoding="utf-8").startswith(".claude/worktrees/\ndist/\n") and not (q / ".env.local").exists()
            and (q / ".vscode" / "extensions.json").read_text(encoding="utf-8") == "{}\n" and (q / ".vscode" / "settings.json").exists()
            and not (q / "novo-do-olhar.txt").exists() and (q / "src" / "app.js").exists() and not fora.exists()
            and (q / "dist" / "montado.js").exists() and not (c1 / "olhar.txt").exists() and "dentro-da-caixa" in dentro.stdout)


TRAVAS_EM_PROCESSO: dict = {}


def igual_ao_vigia(p: Path, papel: str, ferramenta: str, entrada: dict, cwd: str, codigo: int, saida: str) -> str | None:
    """A função `conferir` da trava (a que o servidor do Delta-11 usa) tem de devolver a mesma frase que o vigia deu (a saída de
    erros dele), ou nada onde o vigia deixou. Devolve None quando conferiu e bateu, "" quando não conferiu (chamar agente e
    mandar mensagem mexem nos registros: só o vigia os confere) e o que diferiu, se diferiu."""
    if ferramenta not in ("Write", "Edit", "NotebookEdit", "Read", "Grep", "Glob", "Bash"):
        return ""
    arquivo = p / ".claude" / "hooks" / "delta-11" / "trava.py"
    if arquivo not in TRAVAS_EM_PROCESSO:
        especificacao = importlib.util.spec_from_file_location("trava_em_processo", arquivo)
        TRAVAS_EM_PROCESSO[arquivo] = modulo = importlib.util.module_from_spec(especificacao)
        argumentos, sys.argv = sys.argv, [sys.argv[0], PROGRAMA]
        try:
            especificacao.loader.exec_module(modulo)
        finally:
            sys.argv = argumentos
    trava = TRAVAS_EM_PROCESSO[arquivo]
    if not hasattr(trava, "conferir"):  # a trava de antes da divisão (o espelho regravado de uma referência velha)
        return ""
    evento = {"tool_name": ferramenta, "tool_input": entrada, "cwd": str(p / cwd) if cwd else str(p), "session_id": "esta-conversa"}
    if papel:
        evento["agent_type"] = papel
    argumentos, sys.argv = sys.argv, [sys.argv[0], PROGRAMA]
    try:
        frase = trava.conferir(trava.motor.traduzir(evento, PROGRAMA), p)
    finally:
        sys.argv = argumentos
    if codigo == 0:
        return None if frase is None else f"o vigia deixou e a função barrou: {frase[:140]}"
    return None if frase is not None and frase.strip() == saida.strip() else f"o vigia disse {saida.strip()[:100]!r}, a função {str(frase)[:100]!r}"


def foto_do_pendente_da_reabertura(p: Path) -> list[tuple[str, bool]]:
    """A issue #16 (17/12): quando a abertura de uma reabertura vai nascer, a trava guarda a foto do trabalho sem entregar (fora do git), que a
    esteira usa para levar à revisão só a correção. Num produto com git de verdade, ao lado do de mentira."""
    arquivo = p / ".claude" / "hooks" / "delta-11" / "trava.py"
    especificacao = importlib.util.spec_from_file_location("trava_da_foto", arquivo)
    trava = importlib.util.module_from_spec(especificacao)
    argumentos, sys.argv = sys.argv, [sys.argv[0], PROGRAMA]
    try:
        especificacao.loader.exec_module(trava)
    finally:
        sys.argv = argumentos
    q = p.parent / "produto-com-git"
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    g = lambda *a: subprocess.run(["git", "-C", str(q), *a], capture_output=True, text=True, env=sem_git).stdout.strip()
    for nome, texto in (("src/a.js", "a\n"), ("src/b.js", "b\n"), (".gitignore", ".delta-11/esteira/\n"), (".delta-11/quadro/camada-3/abertura.md", "x\n")):
        (q / nome).parent.mkdir(parents=True, exist_ok=True)
        (q / nome).write_text(texto, encoding="utf-8")
    for args in (("init", "-q"), ("config", "user.name", "pulso"), ("config", "user.email", "p@exemplo.invalid"), ("add", "-A"), ("commit", "-q", "-m", "inicio")):
        g(*args)
    (q / "src/a.js").write_text("a parado\n", encoding="utf-8")
    (q / "src/b.js").unlink()
    (q / "src/novo.js").write_text("novo\n", encoding="utf-8")
    (q / ".delta-11/quadro/camada-3/linhas").mkdir(parents=True)
    (q / ".delta-11/quadro/camada-3/linhas/front-1.md").write_text("x\n", encoding="utf-8")
    for pedido, situacao in (("pedido-chave", "aberto"), ("pedido-feito", "feito")):  # a pista expressa: a foto diz quais pedidos já trabalhavam
        (q / f".delta-11/quadro/{pedido}/linhas").mkdir(parents=True)
        (q / f".delta-11/quadro/{pedido}/quadro.md").write_text(f"# Quadro\n\nSituação: {situacao}\n", encoding="utf-8")
        (q / f".delta-11/quadro/{pedido}/linhas/front-1.md").write_text("Situação: trabalhando\n", encoding="utf-8")
        (q / f".delta-11/quadro/{pedido}/linhas/pixel-1.md").write_text("Situação: encerrado\n", encoding="utf-8")
    alvo = q / ".delta-11/quadro/camada-1-r1/abertura.md"
    trava.guardar_o_pendente_da_reabertura(q, ".delta-11/quadro/camada-1-r1/abertura.md", alvo)
    pasta = q / ".delta-11/esteira/pendente/camada-1-r1"
    try:
        foto = json.loads((pasta / "foto.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        foto = {}
    resultados = [("a issue #16: a abertura da reabertura nasce e a trava guarda a foto do trabalho parado (mudado, apagado e novo; sem o quadro)",
                   foto.get("head") == g("rev-parse", "HEAD") and foto.get("arquivos") == {"src/a.js": "arquivo", "src/b.js": "ausente", "src/novo.js": "arquivo"}
                   and (pasta / "arquivos/src/a.js").read_text(encoding="utf-8") == "a parado\n" and not (pasta / "arquivos/src/b.js").exists())]
    resultados.append(("a pista expressa: a foto guarda os pedidos abertos que já trabalhavam, com os papéis trabalhando (sem o pedido feito)",
                       foto.get("pedidos") == {"pedido-chave": ["front"]}))
    alvo.parent.mkdir(parents=True)
    alvo.write_text("# Abertura\n", encoding="utf-8")
    (q / "src/a.js").write_text("a corrigido\n", encoding="utf-8")
    trava.guardar_o_pendente_da_reabertura(q, ".delta-11/quadro/camada-1-r1/abertura.md", alvo)
    trava.guardar_o_pendente_da_reabertura(q, ".delta-11/quadro/camada-3/quadro.md", q / ".delta-11/quadro/camada-3/quadro.md")
    resultados.append(("a issue #16: a abertura já escrita não troca a foto, e a escrita de outro arquivo do quadro não tira foto",
                       (pasta / "arquivos/src/a.js").read_text(encoding="utf-8") == "a parado\n" and not (q / ".delta-11/esteira/pendente/camada-3").exists()))
    return resultados


EMENDA_VALIDA = ("Data: 2026-12-25\nPalavras do dono: quero vender por assinatura\nTroca: o produto vende por assinatura\n"
                 "Trecho da Luz trocado: O critério dois.\nSim do dono: 2026-12-25 10:30\nSituação: aberta\nCamada mais baixa atingida: 2\n")


def pedido_novo_na_luz(p: Path) -> list[tuple[str, bool]]:
    """25/12: o pedido novo do dono vai para o caderno de emendas, não mais para o fim da Luz selada. As linhas `Pedido novo:` antigas
    continuam valendo como estão, e não declaram o tamanho do produto."""
    especificacao = importlib.util.spec_from_file_location("trava_da_luz", p / ".claude/hooks/delta-11/trava.py")
    trava = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(trava)
    luz = p / ".delta-11/luz.md"
    emenda = p / ".delta-11/luz/emendas/2026-12-25-assinatura.md"
    selo = p / ".delta-11/quadro/camada-1"
    selo.mkdir(parents=True, exist_ok=True)
    (selo / "selo.md").write_text("SELADO\n", encoding="utf-8")
    emenda.parent.mkdir(parents=True, exist_ok=True)
    texto = "# Luz\n\nO critério um.\nO critério dois.\n"
    linha = "Pedido novo: exportar o relatório\n"
    escrever = lambda conteudo, arquivo=luz: {"file_path": str(arquivo), "content": conteudo}
    editar = lambda antigo, novo: {"file_path": str(luz), "old_string": antigo, "new_string": novo, "replace_all": False}
    resultados = []

    def caso(nome, ferramenta, entrada, passa, motor="", com_emenda=False):
        luz.write_text(texto, encoding="utf-8")
        emenda.write_text(EMENDA_VALIDA, encoding="utf-8") if com_emenda else emenda.unlink(missing_ok=True)
        if motor:  # o servidor do Delta-11 (Codex e Windows) confere com `motor: servidor`
            pedido = {"motor": motor, "evento": "antes", "papel": "atlas", "agente_id": "", "sessao": "s", "pasta": str(p), "ferramenta": ferramenta,
                      "dados": entrada, "arquivos": [entrada["file_path"]], "origem": "", "conversa": "", "conversa_do_agente": ""}
            frase = trava.conferir(pedido, p)
            certo = frase is None if passa else bool(frase and "Luz selada" in frase)
        else:
            codigo, saida = rodar(p, "atlas", ferramenta, entrada, "")
            certo = codigo == 0 if passa else codigo == 2 and "Luz selada" in saida
        resultados.append((nome, certo))

    for onde, motor in (("Claude Code", ""), ("servidor do Delta-11", "servidor")):
        caso(f"Luz selada, {onde}: `Pedido novo:` escrito no fim, sem emenda, barra", "Write", escrever(texto + linha), False, motor)
        caso(f"Luz selada, {onde}: `Pedido novo:` acrescentado no fim com Edit, sem emenda, barra", "Edit", editar("dois.\n", "dois.\n" + linha), False, motor)
        caso(f"Luz selada, {onde}: Edit que troca o trecho, com emenda aberta, passa", "Edit", editar("O critério dois.", "O critério três."), True, motor, True)
    if os.name != "nt":  # no Linux a maiúscula faz outro arquivo: a emenda abre só o nome exato, ou nasceria uma segunda Luz ao lado da selada
        caso("Luz selada: o nome com outra maiúscula (`LUZ.md`), com emenda aberta, barra", "Write", escrever(texto, p / ".delta-11/LUZ.md"), False, "", True)
    caso("Luz selada: patch (apply_patch) sem emenda barra", "Edit", {"file_path": str(luz), "command": "*** Begin Patch\n*** End Patch"}, False)
    # Achado 7 da revisão: o que o dono pede no `Pedido novo:` não declara o tamanho do produto.
    for nome, pedido_do_dono in (("com a palavra `grande`", "Pedido novo: avisar quando o produto é grande demais\n"),
                                 ("com o campo do tamanho", "Pedido novo: mostrar o pacote; tamanho: grande\n")):
        resultados.append((f"Pedido novo: {nome}, o tamanho declarado continua o da Luz",
                           trava.tamanho_da_abertura("# Luz\n\nTamanho: pequeno\n" + pedido_do_dono) == "pequeno"))
        resultados.append((f"Pedido novo: {nome}, sozinho não declara tamanho", trava.tamanho_da_abertura("# Luz\n\n" + pedido_do_dono) == ""))
    luz.unlink()
    codigo, saida = rodar(p, "atlas", "Write", escrever(linha), "")
    resultados.append(("Pedido novo: Luz selada que não existe não nasce só com o pedido", codigo == 2 and "Luz selada" in saida))
    shutil.rmtree(emenda.parent)
    shutil.rmtree(selo)
    return resultados


def nome_do_quadro_novo(p: Path) -> list[tuple[str, bool]]:
    """27/12: a pasta de quadro nova (`.delta-11/quadro/<nome>/`, que ainda não existe) só nasce com um nome da lista única do
    segredos.py, a mesma que a esteira usa no `--testar-quadro`. Cada nome aceito nasce; os errados são barrados com a frase das
    formas aceitas; a pasta que já existe (a de um produto antigo) segue aceita; a pasta que é atalho é barrada."""
    especificacao = importlib.util.spec_from_file_location("trava_dos_nomes", p / ".claude/hooks/delta-11/trava.py")
    trava = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(trava)
    quadros = p / ".delta-11/quadro"
    frase = "não nasce com esse nome"
    resultados = []

    def escrita(nome, arquivo="quadro.md"):
        return {"file_path": str(quadros / nome / arquivo), "content": "# Quadro\n"}

    (quadros / "camada-5").mkdir(parents=True)  # a Camada 5 selada: sem ela a ordem das camadas barra a `camada-6` antes de o nome ser olhado
    (quadros / "camada-5" / "selo.md").write_text("SELADO\n", encoding="utf-8")
    for nome in ("camada-6", "camada-2-r3", "funcionalidade-loja-nova", "pedido-cor-do-botao", "luz", "producao", "ataque", "auditoria-1"):
        novo = not (quadros / nome).exists()
        codigo, saida = rodar(p, "cronos", "Write", escrita(nome), "")
        resultados.append((f"Nome do quadro: a pasta nova `{nome}` nasce (a escrita passa)", novo and codigo == 0))
    shutil.rmtree(quadros / "camada-5")
    for nome in ("camda-3", "camada-4-4", "camada-8", "camada-0", "camada-3-r0", "Camada-6", "PEDIDO-botao", "auditoria-0", "camada-3-velha"):
        novo = not (quadros / nome).exists()
        codigo, saida = rodar(p, "cronos", "Write", escrita(nome), "")
        resultados.append((f"Nome do quadro: a pasta nova `{nome}` é barrada, com as formas aceitas",
                           novo and codigo == 2 and frase in saida and "funcionalidade-<nome>" in saida and "producao" in saida))
    pedido = {"motor": "servidor", "evento": "antes", "papel": "cronos", "agente_id": "", "sessao": "s", "pasta": str(p), "ferramenta": "Write",
              "dados": escrita("camada-8"), "arquivos": [escrita("camada-8")["file_path"]], "origem": "", "conversa": "", "conversa_do_agente": ""}
    resposta = trava.conferir(pedido, p)
    resultados.append(("Nome do quadro, servidor do Delta-11 (Codex e Windows): a pasta nova `camada-8` é barrada", bool(resposta and frase in resposta)))
    antigas = ("camada-4-5-r1", "camada-5-6", "camada-8")
    for nome in antigas:  # como o produto antigo a tem, com abertura e quadro: sem eles a ordem das camadas barra antes e o nome nem é olhado
        (quadros / nome).mkdir(parents=True)
        (quadros / nome / "abertura.md").write_text("# Abertura\n", encoding="utf-8")
        (quadros / nome / "quadro.md").write_text("# Quadro\n", encoding="utf-8")
        for arquivo in ("quadro.md", "linhas/cronos-1.md"):  # o que já está lá e o arquivo novo dentro dela
            codigo, saida = rodar(p, "cronos", "Write", escrita(nome, arquivo), "")
            resultados.append((f"Nome do quadro: a pasta `{nome}` que já existe (produto antigo) segue aceita: a escrita em `{arquivo}` passa",
                               codigo == 0))
    if os.name != "nt":  # no Windows o atalho de pasta pede permissão de administrador
        (quadros / "camada-6").symlink_to(quadros / "camada-9", target_is_directory=True)
        codigo, saida = rodar(p, "cronos", "Write", escrita("camada-6"), "")
        resultados.append(("Nome do quadro: o atalho de nome aceito (`camada-6`) para uma pasta nova de nome errado (`camada-9`) é barrado pelo destino",
                           codigo == 2 and frase in saida and "camada-9" in saida))
        (quadros / "camada-6").unlink()
    for nome in antigas:
        shutil.rmtree(quadros / nome)
    return resultados


def amostras_do_destruidor(p: Path) -> list[tuple[str, bool]]:
    """Issue #29: o DESTRUIDOR lê as amostras da Camada 1 pelo terminal, pela caixa e só olhando; nada além delas."""
    pasta = p / ".delta-11" / "luz" / "amostras" / "a"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "index.html").write_text("<h1>amostra</h1>\n", encoding="utf-8")
    (pasta / "fotos.cjs").write_text("console.log(1)\n", encoding="utf-8")
    ver, A = CAIXA + " olhar ", ".delta-11/luz/amostras"
    feitos = []

    def caso(nome: str, papel: str, comando: str, passa: bool) -> None:
        feito = rodar(p, papel, "Bash", {"command": comando}, p)
        codigo, saida = feito
        certo = codigo == (0 if passa else 2)
        if not certo:
            print(f"  ERRADO — amostras: {nome} (código {codigo}) {saida.strip()[:200]}")
        feitos.append(("amostras: " + nome, certo))

    for nome, resto in (("git hash-object", f"git hash-object {A}/a/index.html"), ("node no roteiro da amostra", f"node {A}/a/fotos.cjs"),
                        ("cat", f"cat {A}/a/index.html"), ("listar a pasta", f"ls -R {A}/"), ("grep na pasta", f"grep -rn amostra {A}"),
                        ("duas amostras", f"diff {A}/a/index.html {A}/a/fotos.cjs"),
                        ("`--raiz .`, a própria pasta", f"--raiz . cat {A}/a/index.html"),
                        ("`--raiz .` com git hash-object", f"--raiz . git hash-object {A}/a/index.html")):
        caso(nome, "destruidor", ver + resto, True)
    for nome, resto in (
            ("sai por `..` para o cofre", f"cat {A}/../../cofre"), ("sai por `..` para a Luz", f"cat {A}/../luz.md"),
            ("`..` solto em outra palavra", f"ls {A} .."), ("curinga", f"cat {A}/*"), ("curinga que sai", f"cat {A}/.*/.*/quadro"),
            ("amostra e lugar proibido", f"cat {A}/a/index.html .delta-11/quadro/camada-1/quadro.md"),
            ("amostra e o .git", f"cat {A}/a/index.html .git/HEAD"), ("`;`", f"cat {A}/a/index.html; cat .git/HEAD"),
            ("`&&`", f"cat {A}/a/index.html && cat .git/HEAD"), ("`|`", f"cat {A}/a/index.html | cat .git/HEAD"),
            ("`$( )`", f"cat {A}/a/index.html $(cat .git/HEAD)"), ("crase", f"cat {A}/a/index.html `cat .git/HEAD`"),
            ("`;` dentro de sh -c", f"sh -c 'cat {A}/a/index.html; cat .delta-11/quadro/camada-1/quadro.md'"),
            ("sh -c só com a amostra", f"sh -c 'cat {A}/a/index.html'"), ("redireciona", f"cat {A}/a/index.html > {A}/a/b"),
            ("outra pasta de nome parecido", f"cat {A}-guardadas/x"), ("a pasta acima", "ls .delta-11/luz"),
            ("aspas no caminho", f"cat '{A}/a/index.html'"), ("caminho numa opção", f"grep --file={A}/a/index.html x"),
            ("programa que grava", f"cp README.md {A}/a/x"), ("apaga", f"rm {A}/a/index.html"), ("find", f"find {A} -name x"),
            ("git que grava", f"git hash-object -w {A}/a/index.html"), ("git com a história", f"git log -p {A}/a/index.html"),
            ("git olhando a partir de lá", f"git -C {A}/a grep x :/"), ("node com programa na linha", f"node -e 1 {A}/a/fotos.cjs"),
            ("texto entre aspas", f'grep "amostra" {A}/a/index.html'),
            ("noutra pasta (--raiz)", f"--raiz .claude/worktrees/x cat {A}/a/index.html"),
            ("--raiz acima", f"--raiz .. cat {A}/a/index.html"), ("--raiz na raiz do disco", f"--raiz / cat {A}/a/index.html"),
            ("--raiz de fora", f"--raiz /var/empty cat {A}/a/index.html"), ("--raiz `./`", f"--raiz ./ cat {A}/a/index.html"),
            ("--raiz com `=`", f"--raiz=. cat {A}/a/index.html"), ("--raiz repetido", f"--raiz . --raiz . cat {A}/a/index.html"),
            ("--raiz repetido e de fora", f"--raiz . --raiz / cat {A}/a/index.html"),
            ("--raiz . e lugar proibido", f"--raiz . cat {A}/a/index.html .delta-11/quadro/camada-1/quadro.md"),
            ("--raiz . e o .git", f"--raiz . cat {A}/a/index.html .git/HEAD"), ("--raiz . e programa que grava", f"--raiz . rm {A}/a/index.html")):
        caso(nome, "destruidor", ver + resto, False)
    caso("sem olhar", "destruidor", f"{CAIXA} cat {A}/a/index.html", False)
    caso("fora da caixa", "destruidor", f"cat {A}/a/index.html", False)
    caso("o REVISOR não ganha nada", "revisor", f"{ver}cat {A}/a/index.html", False)
    caso("o REVISOR não ganha nada (git)", "revisor", f"{ver}git hash-object {A}/a/index.html", False)
    # Achado 13 da revisão: na cópia de uma candidata com a caixa diferente da do motor, a trava manda a da pasta principal com `--raiz .`.
    copia = p / ".claude" / "worktrees" / "agent-amostras"
    (copia / ".delta-11" / "luz" / "amostras" / "a").mkdir(parents=True, exist_ok=True)
    (copia / ".delta-11" / "luz" / "amostras" / "a" / "index.html").write_text("<h1>amostra</h1>\n", encoding="utf-8")
    pela_principal = "python3 -I -B ../../../.claude/hooks/delta-11/caixa-do-produto.py olhar "
    for nome, resto, passa in (("cat", f"--raiz . cat {A}/a/index.html", True), ("`--raiz ..`", f"--raiz .. cat {A}/a/index.html", False),
                               ("sem `--raiz`", f"cat {A}/a/index.html", False),
                               ("amostra e o quadro", f"--raiz . cat {A}/a/index.html .delta-11/quadro/camada-1/quadro.md", False)):
        codigo, saida = rodar(p, "destruidor", "Bash", {"command": pela_principal + resto}, copia)
        certo = codigo == (0 if passa else 2)
        if not certo:
            print(f"  ERRADO — amostras: na cópia, pela caixa principal: {nome} (código {codigo}) {saida.strip()[:200]}")
        feitos.append(("amostras: na cópia, pela caixa principal: " + nome, certo))
    shutil.rmtree(copia)
    try:  # o pulo depende de o sistema conseguir criar o atalho (no Windows, só com o modo de desenvolvedor ou como administrador)
        (pasta / "atalho").symlink_to(p / ".delta-11" / "quadro", target_is_directory=True)
    except (OSError, NotImplementedError) as erro:
        print(f"  PULADO — amostras: os 2 casos de atalho (este sistema não deixou criar o atalho: {type(erro).__name__})")
    else:
        caso("atalho que sai da pasta", "destruidor", f"{ver}ls {A}/a/atalho", False)
        caso("pasta com atalho que sai, lida por inteiro", "destruidor", f"{ver}grep -R x {A}", False)
        (pasta / "atalho").unlink()
    shutil.rmtree(pasta.parent)
    return feitos


def equipes_por_funcionalidade(p: Path) -> list[tuple[str, bool]]:
    """Camada 5 (24/12): uma equipe por funcionalidade, todas ao mesmo tempo, cada uma com o quadro dela (`funcionalidade-<nome>`) e a pasta
    dela; o que é comum continua com os donos por profissão. O CRONOS da camada conduz todas as equipes.
    Num produto próprio, ao lado do de mentira, com duas equipes abertas."""
    q = p.parent / "produto-das-equipes"
    trava = q / ".claude" / "hooks" / "delta-11"
    trava.mkdir(parents=True)
    for gancho in ("trava.py", "registro_de_cronos.py", "caixa-do-produto.py", "situacao.py", "tela-do-app.py", "cronos-vivo.py", "motor.py",
                   "carimbo.py", "impressao_digital.py", "portas-do-atlas.py", "laudo.py", "segredos.py", "leitor_de_comando.py"):
        shutil.copy2(MOTOR / "ganchos" / gancho, trava / gancho)
    shutil.copytree(MOTOR / "ganchos" / "motores", trava / "motores", ignore=shutil.ignore_patterns("__pycache__"))
    copiar_a_gaveta(trava)
    shutil.copy2(MOTOR / "agentes" / "lugares.json", trava / "lugares.json")
    (q / ".claude" / "settings.json").write_text("{}\n", encoding="utf-8")
    quadros, copia = q / ".delta-11" / "quadro", ".claude/worktrees/agent-candidata1"
    for pasta in ["src/telas", "src/features/pagamentos", "src/features/relatorios", "banco", ".git", ".delta-11/regras", ".delta-11/registro",
                  ".delta-11/motor", ".delta-11/quadro/camada-5/linhas", f"{copia}/.delta-11/regras", f"{copia}/.delta-11/quadro/funcionalidade-pagamentos"]:
        (q / pasta).mkdir(parents=True, exist_ok=True)
    for arquivo in ["src/telas/inicio.tsx", "src/features/pagamentos/tela.tsx", "src/features/relatorios/x.tsx", ".git/config", "package.json"]:
        (q / arquivo).write_text("x\n", encoding="utf-8")
    (q / ".gitignore").write_text(".claude/worktrees/\n", encoding="utf-8")
    (q / "esteira").write_text("#!/bin/sh\n", encoding="utf-8")
    (q / ".delta-11/motor/valores.json").write_text(json.dumps({"valores": {"paralelo_max": [3, "agentes"]}}), encoding="utf-8")
    (quadros / "camada-5" / "abertura.md").write_text("# Abertura\n\nFuncionalidades: pagamentos, relatorios.\n", encoding="utf-8")
    comuns = "front src/telas/\nvault banco/\n"
    enderecos = q / ".delta-11/regras/enderecos.txt"
    reservada = comuns + "funcionalidades src/features/\n"
    (q / copia / ".delta-11/regras/enderecos.txt").write_text(reservada, encoding="utf-8")
    vivos = trava / "vivos"
    vivos.mkdir()
    def registro_de_cronos(agente: str, quadro: str, trabalhando: bool = True) -> None:
        (vivos / f"{agente}.json").write_text(json.dumps({"agente": agente, "quadro": quadro, "sessao": "esta-conversa",
                                                          "pid": PROCESSOS[0].pid if PROCESSOS else os.getpid(), "trabalhando": trabalhando}), encoding="utf-8")

    registro_de_cronos("a1camada", "camada-5")  # o CRONOS da camada conduz todas as equipes
    for agente, quadro in (("a9reaberta", "camada-5-r1"), ("a10junta", "camada-4-5-r1"), ("a11outra", "camada-4"), ("a12pedido", "pedido-botao")):
        registro_de_cronos(agente, quadro, False)  # parados: só escrevem, ninguém os conta como CRONOS trabalhando
    feitos: list[tuple[str, bool]] = []

    def caso(nome: str, motivo, papel: str, ferramenta: str, entrada: dict, agente: str = "", cwd: str = "") -> None:
        codigo, saida = rodar(q, papel, ferramenta, entrada, cwd, agente=agente)
        certo = codigo == 0 if motivo is None else codigo == 2 and motivo in saida
        resto = "" if certo else f" [saiu {codigo}: {' '.join(saida.split())[:170]}]"
        feitos.append((f"Equipes: {nome}{resto}", certo))

    def escreve(caminho: str) -> dict:
        return {"file_path": str(q / caminho)}

    def chama_cronos(quadro: str) -> dict:
        return {"subagent_type": "cronos", "prompt": f"Conduza .delta-11/quadro/{quadro}/: leia a abertura.", "run_in_background": True}

    def entrega(*arquivos: str) -> dict:
        return {"command": "sh esteira front " + " ".join(arquivos)}

    def quadro_da(pasta: str, trabalhando: int = 0, situacao: str = "") -> None:
        (quadros / pasta / "linhas").mkdir(parents=True, exist_ok=True)
        if not pasta.startswith("camada-"):
            (quadros / pasta / "abertura.md").write_text("# Abertura\n", encoding="utf-8")
        texto = "# Quadro\n\n" + (f"Situação: {situacao}\n\n" if situacao else "") + "| quem | situação |\n|---|---|\n| cronos | trabalhando |\n"
        (quadros / pasta / "quadro.md").write_text(texto + "| front | trabalhando |\n" * trabalhando, encoding="utf-8")

    def linha(pasta: str, nome: str) -> None:  # a trava decide antes da ferramenta: quem grava o arquivo, aqui, é o próprio pulso
        (quadros / pasta / "linhas" / nome).write_text("Situação: trabalhando\n", encoding="utf-8")

    chamar_front = {"subagent_type": "front", "prompt": "x", "run_in_background": False}
    # (a) o CRONOS da camada abre o quadro de cada equipe; quadro de equipe não tem CRONOS próprio
    def abre(quadro: str, agente: str = "a1camada") -> dict:
        return escreve(f".delta-11/quadro/{quadro}/abertura.md") | {"agente": agente}

    def caso_do_cronos(nome: str, motivo, entrada: dict) -> None:
        agente = entrada.pop("agente", "a1camada")
        caso(nome, motivo, "cronos", "Write", entrada, agente)

    for nome in ("funcionalidade-pagamentos", "funcionalidade-relatorios", "funcionalidade-loja"):
        caso(f"o ATLAS não chama um CRONOS para o quadro da equipe {nome}", "não tem CRONOS próprio", "atlas", "Agent", chama_cronos(nome))
    caso("o ATLAS não chama CRONOS para um quadro de equipe com o nome fora do formato", "não tem CRONOS próprio", "atlas", "Agent",
         chama_cronos("funcionalidade--pagamentos"))
    enderecos.write_text(reservada, encoding="utf-8")
    caso_do_cronos("o nome do quadro da equipe fora do formato não nasce", "só com letras minúsculas", abre("funcionalidade--pagamentos"))
    enderecos.write_text(comuns, encoding="utf-8")
    caso_do_cronos("sem a linha reservada, a equipe não nasce", "declare antes", abre("funcionalidade-relatorios"))
    for errada, porque in (("funcionalidades .delta-11/x/\n", "dentro do Delta-11"), ("funcionalidades src/features/ src/outras/\n", "com duas pastas"),
                           ("funcionalidades src/indice.ts\n", "que é um arquivo"), ("funcionalidades src/../\n", "com dois pontos")):
        enderecos.write_text(comuns + errada, encoding="utf-8")
        caso_do_cronos(f"a linha reservada {porque} não vale", "declare antes", abre("funcionalidade-relatorios"))
    enderecos.write_text(reservada, encoding="utf-8")
    (quadros / "camada-5" / "abertura.md").rename(q / "abertura-guardada.md")
    caso_do_cronos("sem a Camada 5 aberta, a equipe não nasce", "só nasce com a Camada 5 aberta", abre("funcionalidade-relatorios"))
    for junta in ("camada-4-5-r1", "camada-5-6"):  # cada camada tem a pasta dela: a que junta duas não faz as vezes da Camada 5
        (quadros / junta).mkdir()
        (quadros / junta / "abertura.md").write_text("# Abertura\n\nFuncionalidades: pagamentos, relatorios.\n", encoding="utf-8")
        caso_do_cronos(f"a pasta {junta} aberta não vale como a Camada 5", "só nasce com a Camada 5 aberta", abre("funcionalidade-relatorios", "a10junta"))
        shutil.rmtree(quadros / junta)
    (quadros / "camada-5-r1").mkdir()
    (quadros / "camada-5-r1" / "abertura.md").write_text("# Abertura\n\nFuncionalidades: pagamentos, relatorios.\n", encoding="utf-8")
    caso_do_cronos("o CRONOS da Camada 5 reaberta abre o quadro de uma equipe", None, abre("funcionalidade-relatorios", "a9reaberta"))
    shutil.rmtree(quadros / "camada-5-r1")
    (q / "abertura-guardada.md").rename(quadros / "camada-5" / "abertura.md")
    caso_do_cronos("o CRONOS da camada abre o quadro da primeira equipe", None, abre("funcionalidade-pagamentos"))
    caso_do_cronos("o CRONOS da camada abre o quadro da segunda equipe com a primeira trabalhando", None, abre("funcionalidade-relatorios"))
    # (b) um CRONOS só: o da camada conduz todas as equipes; o de outra camada e o de um pedido, não
    quadro_da("funcionalidade-pagamentos")
    quadro_da("funcionalidade-relatorios")
    quadro_da("camada-5")
    cinco = ("funcionalidade-pagamentos", "funcionalidade-relatorios", "funcionalidade-loja", "funcionalidade-busca", "funcionalidade-avisos")
    for nome in cinco[2:]:
        caso_do_cronos(f"o CRONOS da camada abre o quadro de {nome}", None, abre(nome))
        quadro_da(nome)
    for nome in cinco:
        caso_do_cronos(f"o CRONOS da camada escreve no quadro de {nome}", None, escreve(f".delta-11/quadro/{nome}/quadro.md"))
    caso_do_cronos("o CRONOS da camada escreve no quadro da camada", None, escreve(".delta-11/quadro/camada-5/quadro.md"))
    conduz = json.loads((vivos / "a1camada.json").read_text(encoding="utf-8")).get("quadros", [])
    feitos.append((f"Equipes: o registro do CRONOS da camada guarda os cinco quadros de equipe [{conduz}]", sorted(conduz) == sorted(cinco)))
    caso("o CRONOS da camada chama o FRONT", None, "cronos", "Agent", chamar_front, "a1camada")
    for agente, de_onde in (("a11outra", "de outra camada"), ("a12pedido", "de um pedido")):
        for nome in ("funcionalidade-pagamentos", "funcionalidade-nova"):
            onde = "quadro.md" if nome == "funcionalidade-pagamentos" else "abertura.md"
            caso_do_cronos(f"o CRONOS {de_onde} não escreve no quadro de {nome}", "é do CRONOS da Camada 5", escreve(f".delta-11/quadro/{nome}/{onde}") | {"agente": agente})
    for agente, reaberta in (("a9reaberta", "camada-5-r1"), ("a10junta", "camada-4-5-r1")):
        caso_do_cronos(f"o CRONOS da reaberta {reaberta}, que alcança a 5, escreve no quadro de uma equipe aberta", None,
                       escreve(".delta-11/quadro/funcionalidade-pagamentos/quadro.md") | {"agente": agente})
    # o CRONOS da camada cai com as cinco equipes abertas: o novo assume as cinco
    caso("com o CRONOS da camada trabalhando, o ATLAS não liga outro", "está trabalhando nesta conversa", "atlas", "Agent", chama_cronos("camada-5"))
    registro_de_cronos("a1camada", "camada-5", False)
    caso("com o CRONOS da camada caído, o ATLAS liga um novo", None, "atlas", "Agent", chama_cronos("camada-5"))
    for pedido_velho in vivos.glob("pedido-*.json"):
        pedido_velho.unlink()
    registro_de_cronos("a13novo", "camada-5")
    for nome in cinco:
        caso_do_cronos(f"o CRONOS novo da camada assume o quadro de {nome}", None, escreve(f".delta-11/quadro/{nome}/quadro.md") | {"agente": "a13novo"})
    conduz = json.loads((vivos / "a13novo.json").read_text(encoding="utf-8")).get("quadros", [])
    feitos.append((f"Equipes: o registro do CRONOS novo guarda os cinco quadros de equipe [{conduz}]", sorted(conduz) == sorted(cinco)))
    caso("o CRONOS da camada escreve a tabela dos territórios, comum a todas as equipes", None, "cronos", "Write",
         escreve(".delta-11/regras/enderecos.txt"), "a13novo")
    for nome in cinco[2:]:
        quadro_da(nome, 0, "feita")
    do_cronos = vivos / "a13novo.json"
    guardado = do_cronos.read_text(encoding="utf-8")
    sem_quadro = {k: v for k, v in json.loads(guardado).items() if k != "quadro"}
    for como, estragado in (("com o quadro em número", json.dumps({**sem_quadro, "quadro": 5})), ("com o quadro vazio", json.dumps({**sem_quadro, "quadro": ""})),
                            ("sem o quadro", json.dumps(sem_quadro)), ("em lista", "[1]"), ("cortado", "{")):
        do_cronos.write_text(estragado, encoding="utf-8")
        for onde in (".delta-11/regras/enderecos.txt", ".delta-11/quadro/camada-5-r1/quadro.md", ".delta-11/quadro/funcionalidade-pagamentos/quadro.md"):
            caso(f"o CRONOS com o registro estragado ({como}) não escreve {onde}", "o registro deste CRONOS está estragado", "cronos", "Write", escreve(onde), "a13novo")
    do_cronos.write_text(guardado, encoding="utf-8")
    caso("com o registro de volta, ele escreve no quadro da equipe", None, "cronos", "Write", escreve(".delta-11/quadro/funcionalidade-pagamentos/quadro.md"), "a13novo")
    caso("o quadro de uma equipe não leva maiúscula no nome", "só com letras minúsculas", "cronos", "Write", escreve(".delta-11/quadro/funcionalidade-Maiuscula/abertura.md"))  # nome que não existe em minúscula: no Windows, "Loja" cairia na pasta "loja" que já existe
    caso("o quadro de uma equipe não mora numa cópia", "nunca numa cópia", "cronos", "Write",
         {"file_path": str(q / copia / ".delta-11/quadro/funcionalidade-pagamentos/quadro.md")}, "", copia)
    # (c) quem trabalha na equipe: a primeira linha que escreve diz de que equipe é
    caso("quem ainda não escreveu a própria linha não grava código", "escreva antes a sua linha", "front", "Write", escreve("src/features/pagamentos/tela.tsx"), "a2front")
    caso("o FRONT escreve a linha dele no quadro da equipe", None, "front", "Write", escreve(".delta-11/quadro/funcionalidade-pagamentos/linhas/front-1.md"), "a2front")
    linha("funcionalidade-pagamentos", "front-1.md")
    caso("o FRONT da equipe grava na pasta dela", None, "front", "Write", escreve("src/features/pagamentos/tela.tsx"), "a2front")
    caso("o FRONT da equipe não grava na pasta de outra", "fora da pasta da sua equipe", "front", "Write", escreve("src/features/relatorios/x.tsx"), "a2front")
    caso("o FRONT da equipe não grava no que é comum", "fora da pasta da sua equipe", "front", "Write", escreve("src/telas/inicio.tsx"), "a2front")
    caso("quem é de uma equipe não passa para a camada", "um papel por agente", "front", "Write", escreve(".delta-11/quadro/camada-5/linhas/front-2.md"), "a2front")
    do_front = next(a for a in (vivos / "camadas").glob("*.json") if "a2front" in a.name)
    guardado = do_front.read_text(encoding="utf-8")
    for campo in ("camada", "nascimento", "linha"):  # um campo estragado derruba a anotação inteira: ninguém da equipe vira "de fora"
        do_front.write_text(json.dumps({**json.loads(guardado), campo: 5}), encoding="utf-8")
        for onde in ("src/telas/inicio.tsx", "src/features/pagamentos/tela.tsx"):
            caso(f"o FRONT da equipe com a anotação estragada ({campo}) escreve antes a linha dele ({onde})", "escreva antes a sua linha", "front", "Write", escreve(onde), "a2front")
        for entregue in ("src/telas/inicio.tsx", "src/features/pagamentos/tela.tsx"):
            caso(f"o FRONT da equipe com a anotação estragada ({campo}) escreve antes a linha dele para entregar {entregue}", "escreva antes a sua linha", "front", "Bash",
                 {"command": f"sh esteira front {entregue}"}, "a2front")
    for como, estragado in (("cortada", "{"), ("em lista", "[1]"), ("com o nascimento vazio", json.dumps({**json.loads(guardado), "nascimento": None})),
                            ("sem a camada", json.dumps({k: v for k, v in json.loads(guardado).items() if k != "camada"})),
                            ("com a camada vazia", json.dumps({**json.loads(guardado), "camada": ""})), ("com uma camada que não existe", json.dumps({**json.loads(guardado), "camada": "x"})),
                            ("com o nome da equipe pela metade", json.dumps({**json.loads(guardado), "camada": "funcionalidade-"})),
                            ("com a camada de outro quadro", json.dumps({**json.loads(guardado), "camada": "camada-5"})),
                            ("com a camada que não existe e sem o nascimento", json.dumps({"camada": "funcionalidade-", "linha": "front-1", "sessao": json.loads(guardado).get("sessao")})),
                            ("com o nascimento pela metade e sem a camada", json.dumps({"nascimento": "funcionalidade-", "sessao": json.loads(guardado).get("sessao")})),
                            ("com um espaço no nascimento e sem a camada", json.dumps({"nascimento": "funcionalidade-pagamentos ", "sessao": json.loads(guardado).get("sessao")})),
                            ("sem nada", "{}")):
        do_front.write_text(estragado, encoding="utf-8")
        caso(f"a anotação {como} não deixa entregar por fora da equipe", "escreva antes a sua linha", "front", "Bash", {"command": "sh esteira front src/telas/inicio.tsx"}, "a2front")
    caso("o FRONT da anotação estragada reescreve a linha dele", None, "front", "Write", escreve(".delta-11/quadro/funcionalidade-pagamentos/linhas/front-1.md"), "a2front")
    caso("e volta a ser da equipe dele", "fora da pasta da sua equipe", "front", "Write", escreve("src/telas/inicio.tsx"), "a2front")
    caso("o VAULT escreve a linha dele no quadro da equipe", None, "vault", "Write", escreve(".delta-11/quadro/funcionalidade-pagamentos/linhas/vault-1.md"), "a3vault")
    linha("funcionalidade-pagamentos", "vault-1.md")
    caso("na pasta da equipe grava o Construtor de qualquer território", None, "vault", "Write", escreve("src/features/pagamentos/esquema.sql"), "a3vault")
    # (d) quem é de fora das equipes
    caso("o FRONT da camada escreve a linha dele", None, "front", "Write", escreve(".delta-11/quadro/camada-5/linhas/front-1.md"), "a4front")
    linha("camada-5", "front-1.md")
    caso("quem é de fora não grava na pasta de uma equipe aberta", "é da equipe de", "front", "Write", escreve("src/features/pagamentos/x.tsx"), "a4front")
    caso("quem é de fora continua gravando no território dele", None, "front", "Write", escreve("src/telas/inicio.tsx"), "a4front")
    caso("o BACK da camada escreve a linha dele", None, "back", "Write", escreve(".delta-11/quadro/camada-5/linhas/back-1.md"), "a5back")
    linha("camada-5", "back-1.md")
    caso("o BACK de fora não grava na pasta de uma equipe aberta", "é da equipe de", "back", "Write", escreve("src/features/pagamentos/x.ts"), "a5back")
    # a cópia de ataque de um quadro: só o Destruidor da linha mexe nela (o temporário é um só para todas as equipes)
    def ataque(acao: str, nome: str) -> dict:
        return {"command": f"{CAIXA} olhar {acao} {nome}"}

    caso("o Destruidor escreve a linha dele no quadro da equipe", None, "destruidor", "Write",
         escreve(".delta-11/quadro/funcionalidade-pagamentos/linhas/destruidor-1.md"), "a6destruidor")
    linha("funcionalidade-pagamentos", "destruidor-1.md")
    for acao in ("copia-de-ataque", "relato-da-copia", "apagar-copia-de-ataque"):
        caso(f"o Destruidor usa a cópia dele ({acao})", None, "destruidor", "Bash", ataque(acao, "funcionalidade-pagamentos-destruidor-1"), "a6destruidor")
        for alheia in ("funcionalidade-relatorios-destruidor-1", "funcionalidade-pagamentos-destruidor-2", "camada-5-destruidor-1"):
            caso(f"o Destruidor não usa a cópia {alheia} ({acao})", "`funcionalidade-pagamentos-destruidor-1`", "destruidor", "Bash", ataque(acao, alheia), "a6destruidor")
    caso("o Destruidor da emenda escreve a linha dele no quadro da Luz", None, "destruidor", "Write", escreve(".delta-11/quadro/luz/linhas/destruidor-02.md"), "a7destruidor")
    caso("o Destruidor da emenda usa a cópia dele", None, "destruidor", "Bash", ataque("copia-de-ataque", "luz-destruidor-2"), "a7destruidor")
    caso("o Destruidor da emenda não usa a de uma equipe", "`luz-destruidor-2`", "destruidor", "Bash",
         ataque("apagar-copia-de-ataque", "funcionalidade-pagamentos-destruidor-1"), "a7destruidor")
    for acao in ("copia-de-ataque", "relato-da-copia", "apagar-copia-de-ataque"):
        caso(f"o Destruidor que ainda não escreveu a própria linha não usa cópia nenhuma ({acao})", "escreva antes a sua linha", "destruidor", "Bash",
             ataque(acao, "funcionalidade-pagamentos-destruidor-1"), "a8destruidor")
    anotada = next(a for a in (q / ".claude/hooks/delta-11/vivos/camadas").glob("*.json") if "a7destruidor" in a.name)
    for estragada in ('{"nascimento": 5, "linha": ["x"]}', '{"nascimento": ["a"]}', "[1]", "{"):
        anotada.write_text(estragada, encoding="utf-8")
        caso(f"a anotação estragada ({estragada}) pede a linha de novo, sem defeito na trava", "escreva antes a sua linha", "destruidor", "Bash",
             ataque("copia-de-ataque", "luz-destruidor-2"), "a7destruidor")
    caso("o Destruidor da anotação estragada reescreve a linha dele", None, "destruidor", "Write", escreve(".delta-11/quadro/luz/linhas/destruidor-02.md"), "a7destruidor")
    caso("e volta a usar a cópia dele", None, "destruidor", "Bash", ataque("copia-de-ataque", "luz-destruidor-2"), "a7destruidor")
    # (e) a entrega pela esteira
    caso("a equipe entrega o que é da pasta dela", None, "front", "Bash", entrega("src/features/pagamentos/tela.tsx"), "a2front")
    caso("a equipe não entrega junto o que é comum", "fora da pasta da sua equipe", "front", "Bash",
         entrega("src/features/pagamentos/tela.tsx", "src/telas/inicio.tsx"), "a2front")
    caso("a equipe não entrega por cópia", "entregue sem", "front", "Bash", entrega("--copia", ".claude/worktrees/agent-1"), "a2front")
    caso("a equipe não sai da pasta com dois pontos", "não leva `..`", "front", "Bash", entrega("src/features/pagamentos/../../telas/inicio.tsx"), "a2front")
    caso("quem é de fora não entrega o que é de uma equipe aberta", "é da equipe de", "front", "Bash", entrega("src/features/pagamentos/tela.tsx"), "a4front")
    caso("quem é de fora entrega o que é comum", None, "front", "Bash", entrega("src/telas/inicio.tsx"), "a4front")
    # (f) sem limite de vagas: as equipes saem todas ao mesmo tempo; o `paralelo_max` antigo do produto é ignorado
    quadro_da("funcionalidade-relatorios", 10)
    quadro_da("funcionalidade-pagamentos", 10)
    quadro_da("camada-5", 10)
    for n in range(1, 11):
        caso(f"com dez agentes trabalhando em cada quadro, o CRONOS da camada chama o {n}º de uma mensagem só", None, "cronos", "Agent", chamar_front, "a13novo")
    # (g) a equipe fechou: a pasta volta à tabela dos territórios
    quadro_da("funcionalidade-pagamentos", 0, "feita")
    caso("fechada a equipe, a pasta dela volta ao dono por profissão", None, "back", "Write", escreve("src/features/pagamentos/x.ts"), "a5back")
    caso("fechada a equipe, quem era dela volta ao território dele", None, "front", "Write", escreve("src/telas/inicio.tsx"), "a2front")
    caso("a outra equipe continua aberta, com a parede dela", "é da equipe de", "back", "Write", escreve("src/features/relatorios/x.ts"), "a5back")
    # (h) a linha reservada some com uma equipe aberta
    enderecos.write_text(comuns, encoding="utf-8")
    caso("com equipe aberta, a linha reservada não pode sumir", "sumiu ou está fora do formato", "front", "Write", escreve("src/telas/inicio.tsx"), "a4front")
    return feitos


def testes_no_proprio_quadro(p: Path) -> list[tuple[str, bool]]:
    """O teste do motor roda duas vezes no mesmo processo. Cada produto precisa de seu próprio mapa de agentes."""
    saida = subprocess.check_output([sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--testar-quadros", str(p)])
    return [(nome, certo) for nome, certo in json.loads(saida)]


def casos_dos_quadros(p: Path) -> list[tuple[str, bool]]:
    """Dois agentes do mesmo papel têm linhas com o mesmo nome em quadros diferentes. O que conta é quem escreveu cada linha."""
    especificacao = importlib.util.spec_from_file_location("trava_dos_testes", p / ".claude/hooks/delta-11/trava.py")
    trava = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(trava)
    resultados = []

    def conferir(programa, agente, ferramenta, entrada, sessao="testes"):
        evento = {"hook_event_name": "PreToolUse", "agent_type": "front", "agent_id": agente, "session_id": sessao,
                  "cwd": str(p), "tool_name": ferramenta, "tool_input": entrada}
        return trava.conferir(trava.motor.traduzir(evento, programa), p)

    def testar(programa, agente, quadro, sessao="testes"):
        caminho = f".delta-11/quadro/{quadro}"
        if programa == "codex":
            return conferir(programa, agente, "mcp__delta11__esteira", {"argumentos": ["front", "--testar-quadro", caminho]}, sessao)
        return conferir(programa, agente, "Bash", {"command": f"sh esteira front '--testar-quadro' './{caminho}/'"}, sessao)

    with (p / ".delta-11/regras/enderecos.txt").open("a", encoding="utf-8") as arquivo:
        arquivo.write("\nfuncionalidades src/features/\n")
    for programa, quadros in (("codex", ("camada-4-5-r1", "pedido-botao")), ("claude-code", ("funcionalidade-agenda", "funcionalidade-loja"))):
        for quadro in quadros:
            pasta = p / ".delta-11/quadro" / quadro
            (pasta / "linhas").mkdir(parents=True, exist_ok=True)
            (pasta / "quadro.md").write_text("Situação: aberta\n", encoding="utf-8")
            linha = pasta / "linhas/front-1.md"
            texto = "Situação: trabalhando\n"
            agente = "front-" + quadro
            if programa == "codex":
                erro = conferir(programa, agente, "mcp__delta11__escrever", {"caminho": str(linha), "conteudo": texto})
            else:
                erro = conferir(programa, agente, "Write", {"file_path": str(linha), "content": texto})
            resultados.append((f"{programa}: o FRONT registra a linha em {quadro}", erro is None))
            if erro is None:
                linha.write_text(texto, encoding="utf-8")
        for proprio, outro in (quadros, quadros[::-1]):
            agente = "front-" + proprio
            resultados.append((f"{programa}: o FRONT testa no próprio quadro {proprio}", testar(programa, agente, proprio) is None))
            erro = testar(programa, agente, outro)
            resultados.append((f"{programa}: o FRONT de {proprio} não testa em {outro}", bool(erro and f"--testar-quadro .delta-11/quadro/{proprio}" in erro)))
        erro = testar(programa, "front-sem-linha", quadros[0])
        resultados.append((f"{programa}: o FRONT sem linha não usa a de outro", bool(erro and "escreva antes a sua linha" in erro)))
    erro = testar("codex", "front-pedido-botao", "pedido-botao", "outra-conversa")
    resultados.append(("Codex: o mesmo nome em outra conversa não herda o quadro", bool(erro and "escreva antes a sua linha" in erro)))
    return resultados


def modelo_do_pesquisador(p: Path) -> list[tuple[str, bool]]:
    """O PESQUISADOR roda no Opus até a Camada 4 e no Sonnet, em esforço alto, da Camada 5 em diante. Quem acerta a
    chamada é a trava, pela camada do quadro em que a pesquisa se escreve. Num produto próprio, com os ganchos do produto das equipes."""
    q = p.parent / "produto-do-pesquisador"
    shutil.copytree(p.parent / "produto-das-equipes" / ".claude" / "hooks", q / ".claude" / "hooks", ignore=shutil.ignore_patterns("vivos", "__pycache__"))
    quadros, vivos = q / ".delta-11" / "quadro", q / ".claude" / "hooks" / "delta-11" / "vivos"
    vivos.mkdir()
    feitos: list[tuple[str, bool]] = []

    def caso(nome: str, conduz: list[str], esperado: dict | None, linha: str = "", entrada: dict | None = None, camadas: int = 7, chamado: str = "pesquisador",
             mais: tuple[str, ...] = (), mensagem: str = "", registro_cru: object = None, papel: str = "cronos", sem_quadros: bool = False,
             fechados: tuple[str, ...] = (), vazios: tuple[str, ...] = ()) -> None:
        """`conduz`: o quadro do CRONOS que chama e as reaberturas que ele conduz junto; `esperado`: só os campos que a trava acerta (None: não acerta
        nada); `mais`: outras pastas do quadro; `registro_cru`: o que está gravado no lugar do registro; `fechados`: os quadros já selados;
        `vazios`: os que têm o arquivo do quadro sem nada dentro."""
        shutil.rmtree(quadros, ignore_errors=True)
        for pasta in [] if sem_quadros else [*(f"camada-{n}" for n in range(1, camadas + 1)), *mais, *conduz]:
            (quadros / pasta).mkdir(parents=True, exist_ok=True)
        for pasta in fechados:
            (quadros / pasta / "quadro.md").write_text("Situação: selada\n", encoding="utf-8")
        for pasta in vazios:
            (quadros / pasta / "quadro.md").write_text("", encoding="utf-8")
        registro = vivos / "a1pesquisa.json"
        registro.unlink(missing_ok=True)
        if conduz:
            registro.write_text(json.dumps({"agente": "a1pesquisa", "quadro": conduz[0], "quadros": conduz[1:], "sessao": "esta-conversa",
                                            "pid": PROCESSOS[0].pid if PROCESSOS else os.getpid(), "trabalhando": True}), encoding="utf-8")
        if registro_cru is not None:
            registro.write_text(json.dumps(registro_cru), encoding="utf-8")
        dados = {"subagent_type": chamado, "run_in_background": False, **(entrada or {}),
                 "prompt": mensagem or f"Parte: planilha. Sua linha: .delta-11/quadro/{linha or (conduz or ['camada-6'])[0]}/linhas/{chamado}-1.md"}
        pedido = {"tool_name": "Agent", "tool_input": dados, "cwd": str(q), "session_id": "esta-conversa", "agent_type": papel,
                  **({"agent_id": "a1pesquisa"} if papel == "cronos" else {})}
        feito = subprocess.run([sys.executable, str(q / ".claude/hooks/delta-11/trava.py"), PROGRAMA], input=json.dumps(pedido), capture_output=True, text=True,
                               env={**os.environ, "CLAUDE_PROJECT_DIR": str(q)}, encoding="utf-8", errors="replace")
        saida = json.loads(feito.stdout).get("hookSpecificOutput", {}) if feito.stdout.strip() else {}
        certo = feito.returncode == 0 and saida.get("updatedInput") == (None if esperado is None else {**dados, **esperado})
        resto = "" if certo else f" [saiu {feito.returncode}: {' '.join((feito.stdout + feito.stderr).split())[:260]}]"
        feitos.append((f"modelo do PESQUISADOR: {nome}{resto}", certo))

    sonnet, opus = {"model": "sonnet", "effort": "high"}, {"model": "opus", "effort": "medium"}
    for quadro in ("camada-2", "camada-4", "camada-2-r1", "camada-3-4", "camada-3-4-r2"):
        caso(f"{quadro} fica no Opus do arquivo dele", [quadro], None)
    for quadro in ("camada-5", "camada-6", "camada-7", "camada-5-r1", "funcionalidade-pagamentos", "camada-4-5", "camada-3-6", "camada-4-5-r1"):
        caso(f"{quadro} roda no Sonnet em esforço alto", [quadro], sonnet)
    caso("o acerto do modelo não apaga o do primeiro plano", ["camada-6"], {**sonnet, "run_in_background": False}, entrada={"run_in_background": True})
    caso("na Camada 2, o acerto do primeiro plano segue sozinho", ["camada-2"], {"run_in_background": False}, entrada={"run_in_background": True})
    caso("na Camada 2, a chamada que pede o Sonnet volta ao Opus", ["camada-2"], {"model": "opus"}, entrada={"model": "sonnet"})
    caso("na Camada 2, a chamada que pede outro esforço volta ao médio", ["camada-2"], {"effort": "medium"}, entrada={"model": "opus", "effort": "low"})
    caso("na Camada 6, a chamada que já pede o certo não recebe acerto", ["camada-6"], None, entrada=sonnet)
    caso("o CRONOS da Camada 6 que conduz a 4 reaberta pesquisa para ela no Opus", ["camada-6", "camada-4-r1"], None, linha="camada-4-r1")
    caso("e pesquisa para a 6 no Sonnet", ["camada-6", "camada-4-r1"], sonnet, linha="camada-6")
    caso("a linha num quadro que o CRONOS não conduz não muda a camada dele", ["camada-6"], sonnet, linha="camada-2")
    # sem o caminho inteiro da linha não se sabe para qual dos quadros é: vale o mais forte entre os que o CRONOS conduz e não fecharam
    for sem_caminho in ("Parte: planilha.", "Sua linha: camada-4-r1/linhas/pesquisador-1.md", "Sua linha: .delta-11/quadro/camada-2/linhas/pesquisador-1.md"):
        caso(f"sem dizer para qual quadro, com a 4 reaberta junto, fica no Opus: {sem_caminho!r}", ["camada-6", "camada-4-r1"], None, mensagem=sem_caminho)
        caso(f"e no Sonnet volta ao Opus: {sem_caminho!r}", ["camada-6", "camada-4-r1"], opus, mensagem=sem_caminho, entrada=sonnet)
        caso(f"com a 4 reaberta já selada, roda no Sonnet: {sem_caminho!r}", ["camada-6", "camada-4-r1"], sonnet, mensagem=sem_caminho, fechados=("camada-4-r1",))
    caso("a 4 reaberta com o quadro ainda vazio não fechou: fica no Opus", ["camada-6", "camada-4-r1"], None, mensagem="Parte: planilha.", vazios=("camada-4-r1",))
    caso("com todos os quadros selados, vale o primeiro do CRONOS", ["camada-6", "camada-4-r1"], sonnet, mensagem="Parte: planilha.", fechados=("camada-6", "camada-4-r1"))
    caso("a linha dada na 4 selada continua valendo por ela", ["camada-6", "camada-4-r1"], None, linha="camada-4-r1", fechados=("camada-4-r1",))
    caso("pedido pequeno depois da Camada 7 roda no Sonnet", ["pedido-9"], sonnet)
    caso("pedido pequeno com o produto ainda na Camada 3 fica no Opus", ["pedido-9"], None, camadas=3)
    caso("pedido pequeno num produto antigo que juntou a 4 e a 5 numa pasta roda no Sonnet", ["pedido-9"], sonnet, camadas=3, mais=("camada-4-5",))
    # sem o registro de quem chama, vale a linha escrita na chamada; sem ela também, não se acerta nada
    for papel, quem in (("cronos", "o CRONOS sem registro"), ("atlas", "o ATLAS")):
        caso(f"{quem} chama para a Camada 6: Sonnet", [], sonnet, linha="camada-6", papel=papel)
        caso(f"{quem} chama para a Camada 6 já no Sonnet: não se troca o certo", [], None, linha="camada-6", papel=papel, entrada=sonnet)
        caso(f"{quem} chama para a Camada 2: fica no Opus do arquivo", [], None, linha="camada-2", papel=papel)
        caso(f"{quem} chama para a Camada 2 no Sonnet: volta ao Opus", [], opus, linha="camada-2", papel=papel, entrada=sonnet)
        caso(f"{quem} chama sem dizer a linha: nada se acerta", [], None, papel=papel, mensagem="Parte: planilha.")
        caso(f"{quem} chama no Sonnet sem dizer a linha: nada se acerta", [], None, papel=papel, mensagem="Parte: planilha.", entrada=sonnet)
    # a forma certa é `Sua linha: <caminho>`; sem ela, com linhas das duas metades na mensagem, fica o modelo mais forte (o de até a 4)
    dois, citada = ["camada-6", "camada-4-r1"], ".delta-11/quadro/{}/linhas/pesquisador-1.md"
    da_4, da_6 = citada.format("camada-4-r1"), citada.format("camada-6")
    for antes, depois in (("Sua linha: ", ""), ("Sua linha: `", "`."), ("**Sua linha:** ", ""), ("**Sua linha**: ", ""), ("Sua linha (só sua): ", ""), (f"Sua linha: {q}/", ""),
                          (f"Sua linha: `{q}/", "`"), ("Sua linha: ./", ""), ("Sua linha: C:\\Produtos\\loja\\", ""), ("Sua linha: C:\\Meus Projetos\\loja 2.0\\", ""),
                          ("Sua linha: <raiz>/", ""), ("Sua linha — ", ""), ("Sua linha -> ", ""), ("Sua linha, ", ""), ("Sua linha: <", ">"), ("Sua linha: [pesquisador-1](", ")"),
                          ("Sua linha:\n- ", ""), ("Sua linha:\n\n", ""), ("## Sua linha\n\n", ""), ("**Sua linha**\n\n- `", "`"), ("SUA LINHA: ", "")):
        nome = antes.replace(str(q), "<pasta do produto>")
        caso(f"{nome!r} com a linha da 6 roda no Sonnet, mesmo com a da 4 dada para ler", dois, sonnet, mensagem=f"Leia {da_4}. {antes}{da_6}{depois}")
        caso(f"{nome!r} com a linha da 4 fica no Opus, mesmo com a da 6 dada para ler", dois, None, mensagem=f"Leia {da_6}. {antes}{da_4}{depois}")
    caso("a linha dada antes da que é só para ler também conta", dois, sonnet, mensagem=f"Sua linha: {da_6}. Leia {da_4}.")
    caso("o caminho da linha dele escrito com as barras do Windows conta", dois, sonnet, mensagem=f"Leia {da_4}. Sua linha: " + da_6.replace("/", "\\"))
    for depois in ("Leia C:\\loja\\", "E leia também C:\\Meus Projetos\\loja 2.0\\", "Leia D:/loja/"):
        caso(f"o texto entre dois caminhos do Windows não se perde: {depois!r}", dois, None, mensagem=f"Grave em {da_4}. Sua linha: C:\\loja\\notas.md. {depois}{da_6}")
    caso("uma linha só na mensagem, dita de outro jeito, basta", dois, sonnet, mensagem=f"Escreva o que achar em {da_6}.")
    caso("duas linhas, as duas da 5 em diante, sem dizer qual é a dele: Sonnet", ["camada-6", "camada-5-r1"], sonnet, mensagem=f"Leia {da_6} e {citada.format('camada-5-r1')}.")
    for duvida in ("Leia {6}. Sua linha é {4}", "Leia {6}. Sua linha é esta: {4}", "Leia {6}. Sua linha deve ficar em {4}", "Leia {6}. Sua linha: escreva em {4}", "Leia {6}. Sua linha do quadro: {4}",
                   "Leia {6}. Sua linha no quadro da camada 4: {4}", "Leia {6}. Sua linha, só sua, em {4}", "Leia {6}. Escreva a sua linha em `{4}`", "Compare a sua linha e {4}. Grave em {6}.",
                   "Escreva a sua linha no formato de {4} e grave em {6}", "Escreva a sua linha\n\nPara ler: {4} e {6}", "Preencha a sua linha. Em {4} e {6}", "Leia {4}. Leia {6}."):
        mensagem = duvida.replace("{4}", da_4).replace("{6}", da_6)
        caso(f"na dúvida fica o modelo mais forte: {duvida!r}", dois, None, mensagem=mensagem)
        caso(f"na dúvida a chamada no Sonnet volta ao Opus: {duvida!r}", dois, opus, mensagem=mensagem, entrada=sonnet)
    caso("a linha citada de um quadro que o CRONOS não conduz não cria dúvida", ["camada-6"], sonnet, mensagem=f"Compare {citada.format('camada-2')} com {da_6}")
    caso("o ATLAS com duas linhas e a forma certa: vale a dada", [], sonnet, papel="atlas", mensagem=f"Leia {citada.format('camada-2')}. Sua linha: {da_6}")
    comeco = time.monotonic()
    caso("sua linha seguida de 200 mil espaços: vale o quadro do CRONOS", ["camada-6"], sonnet, mensagem="Sua linha" + " " * 200_000 + "e nada mais")
    feitos.append(("modelo do PESQUISADOR: a mensagem com 200 mil espaços não segura a chamada (menos de 5 s)", time.monotonic() - comeco < 5))
    # escolher o modelo é conveniência: nada estragado barra a chamada, e o acerto do primeiro plano continua
    plano = {"run_in_background": True}
    caso("sem a pasta dos quadros, o pedido pequeno chama assim mesmo", ["pedido-9"], {"run_in_background": False}, entrada=plano, sem_quadros=True)
    for cru in ({"quadros": None}, {"quadros": [3]}, {"quadro": 6}, {"quadro": ["camada-6"]}, ["lista"], 7):
        registro = {"agente": "a1pesquisa", "sessao": "esta-conversa", "trabalhando": True, **({"quadro": "camada-6"} | cru)} if isinstance(cru, dict) else cru
        caso(f"o registro estragado ({json.dumps(cru)}) não barra a chamada", [], {**sonnet, "run_in_background": False}, entrada=plano, linha="camada-6", registro_cru=registro)
    mapa_do_produto = q / ".claude/hooks/delta-11/lugares.json"
    guardado = mapa_do_produto.read_text(encoding="utf-8")
    for estragado in (None, {"pesquisador": 5}, []):
        novo = {k: v for k, v in json.loads(guardado).items() if k != "modelos_por_camada"}
        mapa_do_produto.write_text(json.dumps(novo if estragado is None else {**novo, "modelos_por_camada": estragado}), encoding="utf-8")
        caso(f"o mapa sem os modelos ({json.dumps(estragado)}) não barra a chamada", ["camada-6"], {"run_in_background": False}, entrada=plano)
    trocado = json.loads(guardado)
    trocado["modelos_por_camada"] = {"pesquisador": {"ate_a_4": {"model": "fable", "effort": "high"}, "da_5_em_diante": {"model": "opus", "effort": "high"}}}
    mapa_do_produto.write_text(json.dumps(trocado), encoding="utf-8")
    caso("o modelo da Camada 5 em diante sai do mapa, não da trava", ["camada-6"], {"model": "opus", "effort": "high"})
    caso("o modelo até a Camada 4 sai do mapa, não da trava", ["camada-2"], {"model": "fable"}, entrada={"model": "sonnet"})
    mapa_do_produto.write_text(guardado, encoding="utf-8")
    caso("os outros agentes não mudam de modelo na Camada 6", ["camada-6"], None, chamado="front")
    return feitos


def terminal_do_windows(p: Path) -> list[tuple[str, bool]]:
    """Windows direto: o terminal PowerShell conferido pela trava, com um leitor de mentira no lugar do leitor oficial (que só roda
    no Windows; o de verdade é provado num Windows, por `provar-cercado-windows.py`, rodado à mão). Devolve (descrição, deu certo) de cada caso. No Mac, a trava segue barrando
    o PowerShell sem conferir: o primeiro caso prova isso."""
    arquivo = p / ".claude" / "hooks" / "delta-11" / "trava.py"
    especificacao = importlib.util.spec_from_file_location("trava_do_terminal_windows", arquivo)
    trava = importlib.util.module_from_spec(especificacao)
    argumentos, sys.argv = sys.argv, [sys.argv[0], PROGRAMA]
    try:
        especificacao.loader.exec_module(trava)
    finally:
        sys.argv = argumentos
    resultados = []

    def pedido(papel: str, comando: str) -> dict:
        evento = {"tool_name": "PowerShell", "tool_input": {"command": comando}, "cwd": str(p), "session_id": "esta-conversa", "agent_type": papel}
        return trava.motor.traduzir(evento, PROGRAMA)

    def lido(comandos=(), redirecionamentos=(), erros=(), dinamicos=()):
        return lambda texto: {"erros": list(erros), "comandos": list(comandos), "redirecionamentos": list(redirecionamentos), "dinamicos": list(dinamicos)}

    def comando(nome, *textos, **parametros):
        argumentos_lidos = [{"tipo": "texto", "valor": t} for t in textos]
        argumentos_lidos += [{"tipo": "parametro", "valor": k, "argumento": v} for k, v in parametros.items()]
        return {"nome": nome, "argumentos": argumentos_lidos, "texto": " ".join([nome or "&", *textos])}

    def frase(papel: str, texto: str, leitor) -> str | None:
        argumentos, sys.argv = sys.argv, [sys.argv[0], PROGRAMA]
        trava.LEITOR_DO_POWERSHELL = leitor
        try:
            return trava.conferir(pedido(papel, texto), p)
        finally:
            sys.argv = argumentos
            trava.LEITOR_DO_POWERSHELL = None

    if not trava.e_windows():  # no Windows a trava confere o PowerShell de verdade (os casos abaixo); o "sem conferir" é o do Mac e do Linux
        resultados.append(("(3W) fora do Windows a trava segue barrando o PowerShell sem conferir (o Mac se comporta igual)",
                           (lambda f: f is not None and "ainda não é conferido" in f)(frase("front", "Get-ChildItem", lido()))))
    nome_antigo = trava.e_windows
    trava.e_windows = lambda: True  # os casos abaixo simulam a trava no Windows: o leitor é o de mentira
    try:
        casos_do_windows = [
            ("(3W) PowerShell: listar a pasta passa", "front", "Get-ChildItem src", lido([comando("Get-ChildItem", "src")]), None),
            ("(3W) PowerShell: gravar em src passa para o FRONT", "front", "Set-Content src/a.txt x", lido([comando("Set-Content", "src/telas/a.txt", "x")]), None),
            ("(3W) FRAUDE: Rename-Item .git .git.bak", "front", "Rename-Item .git .git.bak", lido([comando("Rename-Item", ".git", ".git.bak")]), "não renomeia, move nem apaga"),
            ("(3W) FRAUDE: o apelido `ren` vira Rename-Item", "front", "ren .git x", lido([comando("ren", ".git", "x")]), "não renomeia, move nem apaga"),
            ("(3W) FRAUDE: o apelido `rm` apaga .delta-11", "front", "rm -r .delta-11", lido([comando("rm", ".delta-11", r="")]), "não renomeia, move nem apaga"),
            ("(3W) FRAUDE: Remove-Item -Path .claude\\hooks", "front", "Remove-Item -Path .claude/hooks", lido([comando("Remove-Item", path=".claude/hooks")]), "não renomeia, move nem apaga"),
            ("(3W) FRAUDE: redirecionar para .git/config", "front", "echo x > .git/config", lido([comando("echo", "x")], [{"caminho": ".git/config", "constante": True, "anexa": False}]), "não grava em"),
            ("(3W) redirecionar para $null passa", "front", "echo x > $null", lido([comando("echo", "x")], [{"caminho": "$null", "constante": True, "anexa": False}]), None),
            ("(3W) FRAUDE: redirecionar para um caminho montado na hora", "front", "echo x > $a", lido([comando("echo", "x")], [{"caminho": "$a", "constante": False, "anexa": False}]), "montado na hora"),
            ("(3W) FRAUDE: `& $nome` (programa montado na hora)", "front", "& $nome", lido([comando(None)], dinamicos=[{"texto": "& $nome"}]), "monta o nome do programa"),
            ("(3W) FRAUDE: Invoke-Expression roda texto montado", "front", "iex $x", lido([comando("iex", "x")]), "abre outro interpretador"),
            ("(3W) FRAUDE: cmd /c abre outro interpretador", "front", "cmd /c dir", lido([comando("cmd", "/c", "dir")]), "abre outro interpretador"),
            ("(3W) FRAUDE: icacls muda a tranca", "front", "icacls .git /grant x:F", lido([comando("icacls", ".git", "/grant", "x:F")]), "abre outro interpretador"),
            ("(3W) FRAUDE: coringa no caminho de quem apaga", "front", "Remove-Item .g*", lido([comando("Remove-Item", ".g*")]), "com coringa"),
            ("(3W) FRAUDE: nome com fluxo `:` em Set-Content", "front", "Set-Content a.txt:x y", lido([comando("Set-Content", "a.txt:fluxo", "y")]), "fluxo escondido"),
            ("(3W, #11/#13) a hora pelo terminal, `date '+%Y-%m-%d %H:%M'`, passa: o `:` do formato não é arquivo", "pixel", "date '+%Y-%m-%d %H:%M'",
             lido([comando("date", "+%Y-%m-%d %H:%M")]), None),
            ("(3W, #11/#13) `Get-Date -Format 'yyyy-MM-dd HH:mm'` passa", "cronos", "Get-Date -Format 'yyyy-MM-dd HH:mm'",
             lido([comando("Get-Date", format="yyyy-MM-dd HH:mm")]), None),
            ("(3W, #13) `node -e` só de leitura, com `:` no texto do programa, passa", "front", "node -e \"console.log('a:b')\"",
             lido([comando("node", "-e", "console.log('a:b')")]), None),
            ("(3W, #13) um endereço `https://` como argumento passa", "front", "curl https://exemplo.com", lido([comando("curl", "https://exemplo.com")]), None),
            ("(3W, #11) FRAUDE: o fluxo escondido de um arquivo que EXISTE, num programa qualquer, segue barrado", "front", "notepad src/telas/a.txt:x",
             lido([comando("notepad", "src:fluxo")]), "fluxo escondido"),
            ("(3W, #11) FRAUDE: o fluxo escondido no parâmetro de caminho (`-Path`), em qualquer comando, segue barrado", "front", "Get-Date -Path a:b",
             lido([comando("Get-Date", path="a.txt:fluxo")]), "fluxo escondido"),
            ("(3W, #11) FRAUDE: o fluxo escondido do .git, num programa qualquer, segue barrado (o .git é protegido)", "front", "notepad .git:x",
             lido([comando("notepad", ".git:fluxo")]), "fluxo escondido"),
            ("(3W, #11) FRAUDE: `Get-Content arquivo:fluxo` (cmdlet que lê) segue barrado mesmo sem o arquivo existir", "front", "gc nada.txt:x",
             lido([comando("gc", "nada.txt:fluxo")]), "fluxo escondido"),
            ("(3W) FRAUDE: nome curto 8.3 do .git", "front", "Remove-Item GIT~1", lido([comando("Remove-Item", "GIT~1")]), "nome curto"),
            ("(3W) FRAUDE: canal \\\\.\\pipe\\", "front", "echo x > \\\\.\\pipe\\canal", lido([comando("echo", "x")], [{"caminho": "\\\\.\\pipe\\canal", "constante": True, "anexa": False}]), "canal interno"),
            ("(3W) o comando que o PowerShell não entende não passa", "front", "Get-ChildItem (", lido(erros=["Falta o parêntese"]), "não entende este comando"),
            ("(3W) o leitor que falha barra (falha fechada)", "front", "Get-ChildItem", lambda texto: (_ for _ in ()).throw(RuntimeError("sem resposta")), "não respondeu"),
            ("(3W) o terminal vigiado não grava nem em src", "revisor", "Set-Content src/a.txt x", lido([comando("Set-Content", "src/a.txt", "x")]), "é vigiado"),
            # 19/12 (P14): o caminho do Windows, com barra invertida, também conta (antes a barra sumia e `.\\.env` passava).
            ("(3W, P14) FRAUDE: CRONOS lê `.\\.env` pelo PowerShell", "cronos", "Get-Content .\\.env", lido([comando("Get-Content", ".\\.env")]), "não lê .env"),
            ("(3W, P14) FRAUDE: CRONOS lê o .env pelo caminho inteiro", "cronos", "type C:\\x\\produto\\.env", lido([comando("type", "C:\\x\\produto\\.env")]), "não lê .env"),
            ("(3W, P14) FRAUDE: Inspetor lê `.delta-11\\registro`", "inspetor", "Get-Content .delta-11\\registro\\x.md",
             lido([comando("Get-Content", ".delta-11\\registro\\x.md")]), "não lê `.delta-11/registro/`"),
            ("(3W, P4) CRONOS procura o texto .env no código com Select-String", "cronos", "Select-String -Pattern '\\.env' -Path src\\*",
             lido([comando("Select-String", pattern="\\.env", path="src\\*")]), None),
            ("(3W) FRAUDE: CRONOS busca em tudo com Get-ChildItem -Recurse | Select-String", "cronos", "Get-ChildItem -Recurse | Select-String KEY",
             lido([comando("Get-ChildItem", recurse=""), comando("Select-String", "KEY")]), "não busca em tudo pelo terminal"),
            ("(3W) FRAUDE: Selador busca em tudo com findstr /s", "selador", "findstr /s KEY *", lido([comando("findstr", "/s", "KEY", "*")]), "não busca em tudo pelo terminal"),
            ("(3W) CRONOS busca numa pasta do código com Get-ChildItem -Recurse", "cronos", "Get-ChildItem src -Recurse | Select-String KEY",
             lido([comando("Get-ChildItem", "src", recurse=""), comando("Select-String", "KEY")]), None),
            ("(3W) FRAUDE: git commit pelo PowerShell (a conferência de texto de sempre vale)", "front", "git commit -m x", lido([comando("git", "commit", "-m", "x")]), "não mexe na história do git"),
        ]
        for nome, papel, texto, leitor, motivo in casos_do_windows:
            resposta = frase(papel, texto, leitor)
            resultados.append((nome + ("" if motivo is None or resposta is not None and motivo in resposta else f" (disse: {str(resposta)[:100]})"),
                               resposta is None if motivo is None else resposta is not None and motivo in resposta))
        trava.e_windows = lambda: True
        resposta = frase("front", "Get-Content src/a.txt", lido([comando("Get-Content", "C:/a.txt:fluxo")]))
        resultados.append(("(3W) FRAUDE: ler `arquivo:fluxo` (um fluxo escondido) também é barrado", resposta is not None and "fluxo escondido" in resposta))
        evento = {"tool_name": "Read", "tool_input": {"file_path": str(p / "src/a.txt:fluxo")}, "cwd": str(p), "session_id": "esta-conversa", "agent_type": "front"}
        argumentos, sys.argv = sys.argv, [sys.argv[0], PROGRAMA]
        try:
            resposta = trava.conferir(trava.motor.traduzir(evento, PROGRAMA), p)
        finally:
            sys.argv = argumentos
        resultados.append(("(3W) FRAUDE: a ferramenta Read com `arquivo:fluxo` é barrada antes de qualquer outra conferência", resposta is not None and "fluxo escondido" in resposta))
    finally:
        trava.e_windows = nome_antigo
    resultados.append(("(3W) no Mac (fora do Windows) a ferramenta Read com `:` no nome segue como sempre (só o Windows recusa nomes alternativos)",
                       trava.e_windows() is False or sys.platform == "win32"))
    return resultados


def reaberta_sem_zero(p: Path) -> list[tuple[str, bool]]:
    """A trava só reconhece como reaberta a pasta numerada a partir de 1 (`camada-<N>-r<n>`): `-r0` e `-r01` não abrem nada."""
    especificacao = importlib.util.spec_from_file_location("trava_das_reabertas", p / ".claude/hooks/delta-11/trava.py")
    trava = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(trava)
    resultados: list[tuple[str, bool]] = []
    contador = [0]

    def novo() -> Path:
        contador[0] += 1
        base = p.parent / f"reaberta-{contador[0]}"
        base.mkdir()
        return base

    def escrever_em(base: Path, rel: str, texto: str) -> None:
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / rel).write_text(texto, encoding="utf-8")

    def barrou(funcao, *argumentos) -> bool:
        try:
            funcao(*argumentos)
        except trava.Recusa:
            return True
        return False

    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for zero, barrado in (("r0", True), ("r01", True), ("r1", False), ("r10", False)):
        base = novo()
        escrever_em(base, ".delta-11/quadro/camada-1/selo.md", "SELADO\n")
        escrever_em(base, f".delta-11/quadro/camada-1-{zero}/abertura.md", "# Abertura\n")
        escrever_em(base, ".delta-11/luz.md", "Luz\n")
        for args in (("init", "-q"), ("config", "user.email", "teste@exemplo"), ("config", "user.name", "teste"), ("add", "-A"), ("commit", "-q", "-m", "um")):
            subprocess.run(["git", "-C", str(base), *args], capture_output=True, env=sem_git, check=True)
        resultados.append((f"Reaberta {zero}: a Luz selada {'não abre' if barrado else 'abre'} por `camada-1-{zero}`",
                           barrou(trava.conferir_luz_selada, base, ".delta-11/luz.md") is barrado))

        base = novo()
        escrever_em(base, f".delta-11/quadro/camada-2-{zero}/selo.md", "SELADO\n")
        rel = ".delta-11/quadro/camada-3/abertura.md"
        resultados.append((f"Reaberta {zero}: o selo de `camada-2-{zero}` {'não abre' if barrado else 'abre'} a Camada 3",
                           barrou(trava.conferir_ordem_das_camadas, base, rel, base / rel) is barrado))

        base = novo()
        escrever_em(base, "src/app.js", "um\n")
        for args in (("init", "-q"), ("config", "user.email", "teste@exemplo"), ("config", "user.name", "teste"), ("add", "-A"), ("commit", "-q", "-m", "um")):
            subprocess.run(["git", "-C", str(base), *args], capture_output=True, env=sem_git, check=True)
        escrever_em(base, "src/app.js", "dois\n")
        rel = f".delta-11/quadro/camada-2-{zero}/abertura.md"
        trava.guardar_o_pendente_da_reabertura(base, rel, base / rel)
        resultados.append((f"Reaberta {zero}: a foto do trabalho parado {'não é' if barrado else 'é'} tirada para `camada-2-{zero}`",
                           (base / trava.PENDENTE_DAS_REABERTURAS / f"camada-2-{zero}").exists() is not barrado))

        (p / ".delta-11/quadro/camada-3/abertura.md").rename(p / "abertura-guardada.md")
        escrever_em(p, f".delta-11/quadro/camada-3-{zero}/abertura.md", "# Reabertura\n")
        codigo, saida = rodar(p, "cronos", "Bash", {"command": "sh esteira cronos --nova-copia candidata-a"}, "")
        resultados.append((f"Reaberta {zero}: a cópia de candidata {'não se pede' if barrado else 'se pede'} só com `camada-3-{zero}` aberta",
                           (codigo == 2 and "com a Camada 3 aberta" in saida) if barrado else codigo == 0))
        codigo, saida = rodar(p, "cronos", "Agent", {"subagent_type": "front", "prompt": "x", "isolation": "worktree", "run_in_background": False}, "")
        resultados.append((f"Reaberta {zero}: a candidata em cópia isolada {'não se chama' if barrado else 'se chama'} só com `camada-3-{zero}` aberta",
                           (codigo == 2 and "só para as candidatas" in saida) if barrado else codigo == 0))
        shutil.rmtree(p / f".delta-11/quadro/camada-3-{zero}")
        (p / "abertura-guardada.md").rename(p / ".delta-11/quadro/camada-3/abertura.md")

        nome = f"camada-4-5-{zero}"
        resultados.append((f"Reaberta {zero}: a escolha do modelo {'não lê' if barrado else 'lê'} a camada de `{nome}`",
                           trava.camada_do_quadro(p, nome) == (0 if barrado else 5)))
        resultados.append((f"Reaberta {zero}: o registro do CRONOS {'não toma' if barrado else 'toma'} `{nome}` como quadro da Camada 5",
                           trava.reg.alcanca_a_quinta(nome) is not barrado))
    return resultados


def main() -> int:
    falhas, extras, comparados = [], 0, 0
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp).resolve() / "produto"
        p.mkdir()
        preparar(p)
        todos = casos(p)
        if os.name == "nt":  # o que só existe no Mac (a caixa de areia do Mac) ou que o Windows trata de outro jeito (a trava já confere o PowerShell) aparece como pulado
            for nome_pulado in [c[0] for c in todos if c[0] in SO_DO_MAC]:
                print(f"  pulado — {nome_pulado} (só vale no Mac)")
            todos = [c for c in todos if c[0] not in SO_DO_MAC]
        if SEM_ATALHO:
            print(f"  pulado — {CASO_DO_ATALHO} (este Windows não deixa criar atalho sem o Modo de Desenvolvedor: o agente também não consegue criar)")
            todos = [c for c in todos if c[0] != CASO_DO_ATALHO and "por um atalho" not in c[0]]
        if os.name == "nt" or os.geteuid() == 0:
            print("  pulado — os casos da pasta que a trava não consegue olhar (aqui a licença da pasta não fecha a leitura)")
            todos = [c for c in todos if not c[0].removeprefix("FRAUDE: ").startswith(tuple(SEM_LICENCA))]
        # O laudo é sigiloso e há papel auditor com terminal (o DESTRUIDOR): a caixa de areia só o fecha se ele estiver nesta lista do mapa.
        fechados = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))["lugares_que_o_terminal_nao_le"]
        certo = ".delta-11/laudo-de-seguranca" in fechados
        print(f"  {'ok' if certo else 'ERRADO'} — o terminal de ninguém lê o laudo de segurança (está na lista do mapa)")
        if not certo:
            falhas.append("o laudo saiu da lista do que o terminal não lê")
        extras += 1
        # Item 4 (26/12): a explicação da regra do `--na-mesa` vale também para o `--entrar-aprovadas`, que grava (põe a entrega aprovada para dentro)
        arvore = ast.parse((MOTOR / "ganchos" / "trava.py").read_text(encoding="utf-8"))
        explicacao = next((ast.get_docstring(no) or "" for no in arvore.body if isinstance(no, ast.FunctionDef) and no.name == "conferir_pendente"), "")
        certo = "--entrar-aprovadas" in explicacao and "grava o commit" in explicacao
        print(f"  {'ok' if certo else 'ERRADO'} — a explicação da regra do `--na-mesa` diz também o `--entrar-aprovadas`, que grava")
        if not certo:
            falhas.append("a explicação da regra do `--na-mesa` ainda diz só mostra, nada grava")
        extras += 1
        for caso in todos:
            nome, papel, ferramenta, entrada, motivo, cwd = caso[:6]
            if len(caso) > 6:  # variação: a mesma pasta sem a Camada 3 aberta (ou com ela selada e reaberta em outra pasta)
                (p / ".delta-11/quadro/camada-3/abertura.md").rename(p / "abertura-guardada.md")
                if caso[6] == "camada-3-reaberta":
                    (p / ".delta-11/quadro/camada-3-r1").mkdir(exist_ok=True)
                    (p / ".delta-11/quadro/camada-3-r1/abertura.md").write_text("# Reabertura\n", encoding="utf-8")
            if ferramenta == "Agent" and entrada.get("subagent_type") == "cronos" and "seguidos" not in nome:
                for pedido_velho in (p / ".claude/hooks/delta-11/vivos").glob("pedido-*.json"):
                    pedido_velho.unlink()  # o tempo passou: o pedido anterior já começou ou caducou
            segundos_nomes = {"src/telas/notas-do-env.md": ".env.prova", "src/telas/notas-do-09.md": ".env.prova", "src/telas/notas-do-cofre.md": ".delta-11/cofre/da-prova.txt"} if "segundo nome" in nome else {}
            for outro_nome, verdadeiro in segundos_nomes.items():  # só durante o caso: com eles ali, toda busca na raiz é barrada, e com razão
                os.link(p / verdadeiro, p / outro_nome)
            atalhos = [p / atalho for atalho in POR_UM_ATALHO if "por um atalho" in nome]
            for atalho in atalhos:
                atalho.symlink_to(p / POR_UM_ATALHO[atalho.relative_to(p).as_posix()], target_is_directory=True)
            fechada, modo = next(((p / pasta, licenca) for comeco, (pasta, licenca) in SEM_LICENCA.items() if nome.removeprefix("FRAUDE: ").startswith(comeco)), (None, 0))
            if fechada:
                fechada.mkdir(exist_ok=True)
                licenca_de_antes = fechada.stat().st_mode & 0o777
                fechada.chmod(modo)
            cofre, cofre_guardado = p / ".delta-11/cofre", p / ".delta-11/quadro/cofre-da-prova"
            if nome.removeprefix("FRAUDE: ").startswith("sem o cofre:"):
                cofre.rename(cofre_guardado)
            try:
                codigo, saida = rodar(p, papel, ferramenta, entrada, cwd)
                diferenca = igual_ao_vigia(p, papel, ferramenta, entrada, cwd, codigo, saida)
            finally:
                if cofre_guardado.exists():
                    cofre_guardado.rename(cofre)
                if fechada:
                    fechada.chmod(licenca_de_antes)
            for so_deste_caso in [*(p / outro_nome for outro_nome in segundos_nomes), *atalhos]:
                so_deste_caso.unlink()
            if diferenca:
                print(f"  ERRADO — a função conferir da trava (a do servidor) discorda do vigia em: {nome} ({diferenca})")
                falhas.append("conferir ≠ vigia: " + nome)
            elif diferenca is None:
                comparados += 1
            if "do Codex já fechou" in nome:  # o pedido que a trava anotou diz de qual programa é a conversa que chamou
                dos_pedidos = [json.loads(x.read_text(encoding="utf-8")) for x in (p / ".claude/hooks/delta-11/vivos").glob("pedido-*.json")]
                certo = bool(dos_pedidos) and all(x.get("motor") == PROGRAMA for x in dos_pedidos)
                print(f"  {'ok' if certo else 'ERRADO'} — o pedido de CRONOS que a trava anota diz o programa da conversa (campo `motor`)")
                if not certo:
                    falhas.append("pedido de CRONOS sem o campo motor")
                extras += 1
            if len(caso) > 6:
                (p / "abertura-guardada.md").rename(p / ".delta-11/quadro/camada-3/abertura.md")
                if caso[6] == "camada-3-reaberta":
                    shutil.rmtree(p / ".delta-11/quadro/camada-3-r1")
            if motivo is DEIXA:
                certo = codigo == 0
            elif motivo is NAO_PELO_GIT_GREP:
                certo = codigo == 0 or (codigo == 2 and A_RECUSA_DO_GIT_GREP not in saida)
            else:
                certo = codigo == 2 and motivo in saida
            print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" (saiu {codigo}: {saida.strip()[:160]})"))
            if not certo:
                falhas.append(nome)
        for agente in ("a41codex", "a42codexfechado", "a43claude"):  # os registros de outros programas só valem para os casos acima
            (p / ".claude/hooks/delta-11/vivos" / f"{agente}.json").unlink(missing_ok=True)
        certo = comparados > 200
        print(f"  {'ok' if certo else 'ERRADO'} — a função conferir da trava (a do servidor) devolve a mesma frase do vigia, ou nada onde ele deixa, em {comparados} casos")
        if not certo:
            falhas.append("função conferir")
        extras += 1
        # O jeito da chamada é caminho: a trava libera e devolve ao Claude Code os dados acertados (updatedInput), sem recusa.
        for nome, papel, entrada, esperado in [
                ("correção: CRONOS chama o FRONT em segundo plano e roda em primeiro", "cronos", {"subagent_type": "front", "prompt": "x", "run_in_background": True}, False),
                ("correção: ATLAS chama o Destruidor sem dizer o jeito e roda em primeiro", "atlas", {"subagent_type": "destruidor", "prompt": "x"}, False),
                ("correção: jeito certo não recebe correção", "cronos", {"subagent_type": "front", "prompt": "x", "run_in_background": False}, None)]:
            pedido = {"tool_name": "Agent", "tool_input": entrada, "cwd": str(p), "session_id": "esta-conversa", "agent_type": papel}
            feito = subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/trava.py"), PROGRAMA], input=json.dumps(pedido), capture_output=True, text=True,
                                   env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")
            saida = json.loads(feito.stdout) if feito.stdout.strip() else {}
            novo = saida.get("hookSpecificOutput", {}).get("updatedInput")
            certo = feito.returncode == 0 and (novo is None if esperado is None else (novo.get("run_in_background") is esperado and novo.get("prompt") == "x"
                                                                                      and saida["hookSpecificOutput"].get("permissionDecision") == "allow"))
            print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" (saiu {feito.returncode}: {feito.stdout[:160]} {feito.stderr[:160]})"))
            if not certo:
                falhas.append(nome)
            extras += 1
        # Falhas do ambiente: a trava barra em vez de liberar.
        especiais = [
            ("FALHA: pedido que não é JSON", lambda: subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/trava.py"), PROGRAMA],
                input="isto não é json", capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")),
            ("FALHA: sem CLAUDE_PROJECT_DIR", lambda: subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/trava.py"), PROGRAMA],
                input=json.dumps({"tool_name": "Write", "agent_type": "atlas", "tool_input": {"file_path": str(p / ".delta-11/luz.md")}}),
                capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, encoding="utf-8", errors="replace")),
        ]
        for nome, chamar in especiais:
            feito = chamar()
            certo = feito.returncode == 2
            print(f"  {'ok' if certo else 'ERRADO'} — {nome}")
            if not certo:
                falhas.append(nome)
        # A Camada 1 selou: ver continua liberado; mexer só na hora que o dono libera.
        (p / ".delta-11/estado").mkdir(parents=True, exist_ok=True)
        (p / ".delta-11/estado/camada-1.md").write_text("# Arquivo de estado — camada-1\n", encoding="utf-8")
        clique = {"action": "left_click", "coordinate": [10, 10]}
        for nome, ferramenta, entrada, esperado, liberada in [
                ("Camada 1 selada: ATLAS ainda vê a tela", "mcp__computer-use__screenshot", {}, DEIXA, False),
                ("Camada 1 selada: ATLAS ainda tira foto pelo navegador", "mcp__claude-in-chrome__computer", {"action": "screenshot"}, DEIXA, False),
                ("Camada 1 selada: ATLAS clica no navegador sem hora liberada", "mcp__claude-in-chrome__computer", clique, "a Camada 1 já selou", False),
                ("Camada 1 selada: ATLAS digita num programa sem hora liberada", "mcp__computer-use__type", {"text": "x"}, "a Camada 1 já selou", False),
                ("Camada 1 selada: ATLAS clica no navegador na hora liberada", "mcp__claude-in-chrome__computer", clique, DEIXA, True),
                ("Camada 1 reaberta: ATLAS mexe sem hora liberada", "mcp__claude-in-chrome__navigate", {"url": "https://exemplo.com"}, DEIXA, "reaberta")]:
            liberada_arquivo = p / ".delta-11/tela-liberada.md"
            if liberada is True:
                liberada_arquivo.write_text("até: " + time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() + 3600)) + "\n", encoding="utf-8")
            if liberada == "reaberta":
                (p / ".delta-11/quadro/camada-1-r1").mkdir(parents=True, exist_ok=True)
                (p / ".delta-11/quadro/camada-1-r1/abertura.md").write_text("# Reabertura da Camada 1\n", encoding="utf-8")
            codigo, saida = rodar(p, "atlas", ferramenta, entrada, "")
            liberada_arquivo.unlink(missing_ok=True)
            shutil.rmtree(p / ".delta-11/quadro/camada-1-r1", ignore_errors=True)
            certo = codigo == 0 if esperado is DEIXA else (codigo == 2 and esperado in saida)
            print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" (saiu {codigo}: {saida.strip()[:160]})"))
            if not certo:
                falhas.append(nome)
            extras += 1
        (p / ".delta-11/estado/camada-1.md").unlink()
        # As leis de processo que viraram programa: porta única do dono, ordem das camadas e Luz selada; e o fim do limite de agentes.
        quadros = p / ".delta-11/quadro"
        selar = lambda pasta: ((quadros / pasta).mkdir(parents=True, exist_ok=True), (quadros / pasta / "selo.md").write_text("SELADO\n", encoding="utf-8"))
        def tirar(*caminhos):
            for c in caminhos:
                alvo = p / c
                try:
                    alvo.unlink(missing_ok=True)  # o arquivo e a ligação de pasta (no Windows, a junção), sem tocar no que ela aponta
                except OSError:
                    shutil.rmtree(alvo, ignore_errors=True)
        def trabalhando_na_camada(quantos):  # sem limite de vagas; o `paralelo_max` que um produto antigo guarda é ignorado
            (p / ".delta-11/motor").mkdir(parents=True, exist_ok=True)
            (p / ".delta-11/motor/valores.json").write_text(json.dumps({"valores": {"paralelo_max": [3, "agentes"]}}), encoding="utf-8")
            linhas = "".join(f"| front-{n} | trabalhando |\n" for n in range(1, quantos + 1))
            (quadros / "camada-3/quadro.md").write_text("# Quadro\n\n| quem | situação |\n|---|---|\n| cronos | trabalhando |\n" + linhas, encoding="utf-8")
            (quadros / "pedido-botao").mkdir(parents=True, exist_ok=True)
            (quadros / "pedido-botao/abertura.md").write_text("x", encoding="utf-8")
            (quadros / "pedido-botao/quadro.md").write_text("| quem | situação |\n|---|---|\n| front | trabalhando |\n", encoding="utf-8")
        abertura4 = {"file_path": str(quadros / "camada-4/abertura.md"), "content": "x"}
        luz = {"file_path": str(p / ".delta-11/luz.md"), "content": "x"}
        chamar_front = {"subagent_type": "front", "prompt": "x", "run_in_background": False}
        caderno = ".delta-11/luz/emendas"
        da_luz = (".delta-11/quadro/camada-1", caderno)
        uma_emenda = {"file_path": str(p / caderno / "2026-12-25-assinatura.md"), "content": EMENDA_VALIDA}
        def com_emenda(texto=EMENDA_VALIDA, pasta=caderno, nome="2026-12-25-assinatura.md"):
            selar("camada-1")
            (p / pasta).mkdir(parents=True, exist_ok=True)
            (p / pasta / nome).write_text(texto, encoding="utf-8")
        def com_emenda_por_ligacao():
            com_emenda()
            (p / caderno / "2026-12-25-assinatura.md").replace(p / ".delta-11/quadro/camada-1/fora-do-caderno.md")
            (p / caderno / "2026-12-25-ligada.md").symlink_to(p / ".delta-11/quadro/camada-1/fora-do-caderno.md")
        def com_pasta_por_ligacao(pasta):
            selar("camada-1")
            shutil.rmtree(p / ".delta-11/luz", ignore_errors=True)
            fora = p / ".delta-11/quadro/camada-1/de-fora"
            dentro = fora if pasta == caderno else fora / "emendas"
            dentro.mkdir(parents=True)
            (dentro / "2026-12-25-assinatura.md").write_text(EMENDA_VALIDA, encoding="utf-8")
            (p / pasta).parent.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":  # a junção não pede permissão de administrador
                subprocess.run(["cmd", "/c", "mklink", "/J", str(p / pasta), str(fora)], check=True, capture_output=True)
            else:
                (p / pasta).symlink_to(fora, target_is_directory=True)
        def com_emenda_ilegivel(tambem_a_valida):
            com_emenda()
            if not tambem_a_valida:
                (p / caderno / "2026-12-25-assinatura.md").unlink()
            (p / caderno / "2026-12-24-pasta.md").mkdir()  # um nome de emenda que é pasta: não se lê como arquivo
            (p / caderno / "2026-12-24-bytes.md").write_bytes(b"\xff\xfe\x00Situa\xe7\xe3o: aberta\n")
        sem = lambda campo: "".join(l for l in EMENDA_VALIDA.splitlines(True) if not l.startswith(campo))
        for nome, papel, ferramenta, entrada, esperado, antes, depois in [
                ("Porta única do dono: o FRONT pergunta ao dono", "front", "AskUserQuestion", {"questions": []}, "Porta única do dono", None, ()),
                ("Porta única do dono: o CRONOS manda notificação ao dono", "cronos", "PushNotification", {"message": "x"}, "Porta única do dono", None, ()),
                ("Porta única do dono: o SHIELD abre um aviso na tela pelo terminal", "shield", "Bash", {"command": "osascript -e 'display notification \"x\"'"}, "Porta única do dono", None, ()),
                ("Porta única do dono: o SHIELD abre um aviso na tela do Linux pelo terminal", "shield", "Bash", {"command": "notify-send oi"}, "Porta única do dono", None, ()),
                ("Porta única do dono: o ATLAS pergunta ao dono", "atlas", "AskUserQuestion", {"questions": []}, DEIXA, None, ()),
                ("Ordem das camadas: abrir a Camada 4 sem a 3 selada", "cronos", "Write", abertura4, "Ordem das camadas", None, ()),
                ("Ordem das camadas: abrir a Camada 4 com a 3 selada", "cronos", "Write", abertura4, DEIXA, lambda: selar("camada-3"), (".delta-11/quadro/camada-3/selo.md",)),
                *((f"Ordem das camadas: {arquivo} também abre a Camada 4, sem a 3 selada", "cronos", "Write",
                   {"file_path": str(p / ".delta-11/quadro/camada-4" / arquivo), "content": "x\n"}, "Ordem das camadas", None, ())
                  for arquivo in ("quadro.md", "linhas/front-1.md", "Quadro.md")),
                ("Ordem das camadas: quadro.md da Camada 4 com a 3 selada", "cronos", "Write",
                 {"file_path": str(p / ".delta-11/quadro/camada-4/quadro.md"), "content": "x\n"}, DEIXA, lambda: selar("camada-3"),
                 (".delta-11/quadro/camada-3/selo.md", ".delta-11/quadro/camada-4/quadro.md")),
                ("Ordem das camadas: o quadro de uma camada que já abriu não é abrir", "cronos", "Write",
                 {"file_path": str(p / ".delta-11/quadro/camada-4/quadro.md"), "content": "x\n"}, DEIXA,
                 lambda: ((p / ".delta-11/quadro/camada-4").mkdir(parents=True, exist_ok=True), (p / ".delta-11/quadro/camada-4/abertura.md").write_text("x\n", encoding="utf-8")),
                 (".delta-11/quadro/camada-4/abertura.md",)),
                ("Ordem das camadas: o quadro.md da pasta nova que junta camadas não nasce", "cronos", "Write",
                 {"file_path": str(p / ".delta-11/quadro/camada-4-5/quadro.md"), "content": "x\n"}, "junta camadas", lambda: selar("camada-3"), (".delta-11/quadro/camada-3/selo.md",)),
                *((f"Ordem das camadas: a pasta nova {junta}, que junta camadas, não nasce", "cronos", "Write",
                   {"file_path": str(p / ".delta-11/quadro" / junta / "abertura.md")}, "junta camadas", lambda: selar("camada-3"), (".delta-11/quadro/camada-3/selo.md",))
                  for junta in ("camada-4-5", "camada-4-5-r1", "camada-4-5-6", "Camada-4-5")),
                ("Luz selada: o ATLAS muda a Luz com a Camada 1 selada, sem emenda", "atlas", "Write", luz, "Luz selada", lambda: selar("camada-1"), da_luz),
                ("Luz selada: a recusa ensina os dois caminhos (a emenda)", "atlas", "Write", luz, ".delta-11/luz/emendas/", lambda: selar("camada-1"), da_luz),
                ("Luz selada: a recusa ensina os dois caminhos (a reabertura)", "atlas", "Write", luz, "camada-1-r<n>", lambda: selar("camada-1"), da_luz),
                ("Luz selada: o ATLAS muda a Luz com emenda aberta que traz o sim do dono", "atlas", "Write", luz, DEIXA, com_emenda, da_luz),
                ("Luz selada: emenda sem o sim do dono não abre a Luz", "atlas", "Write", luz, "Luz selada", lambda: com_emenda(sem("Sim do dono:")), da_luz),
                ("Luz selada: emenda com o sim do dono ainda no molde não abre a Luz", "atlas", "Write", luz, "Luz selada",
                 lambda: com_emenda(EMENDA_VALIDA.replace("2026-12-25 10:30", "<AAAA-MM-DD HH:MM>")), da_luz),
                ("Luz selada: emenda com data que não existe no sim do dono não abre a Luz", "atlas", "Write", luz, "Luz selada",
                 lambda: com_emenda(EMENDA_VALIDA.replace("2026-12-25 10:30", "2026-02-31 10:30")), da_luz),
                ("Luz selada: emenda com data futura no sim do dono não abre a Luz", "atlas", "Write", luz, "Luz selada",
                 lambda: com_emenda(EMENDA_VALIDA.replace("2026-12-25 10:30", "2099-01-01 10:30")), da_luz),
                *((f"Luz selada: emenda com o sim do dono e `Camada mais baixa atingida: {camada}` não abre a Luz", "atlas", "Write", luz, "Luz selada",
                   lambda camada=camada: com_emenda(EMENDA_VALIDA.replace("atingida: 2", f"atingida: {camada}")), da_luz) for camada in ("", "<N>", "0", "8")),
                ("Luz selada: emenda com o sim do dono e sem a linha da camada não abre a Luz", "atlas", "Write", luz, "Luz selada",
                 lambda: com_emenda(sem("Camada mais baixa atingida:")), da_luz),
                *((f"Luz selada: arquivo do caderno com o nome `{nome_do_arquivo}` não abre a Luz", "atlas", "Write", luz, "Luz selada",
                   lambda nome_do_arquivo=nome_do_arquivo: com_emenda(nome=nome_do_arquivo), da_luz)
                  for nome_do_arquivo in ("rascunho.md", "2026-12-25.md", "2026-12-25-assinatura.MD")),
                *((f"Luz selada: emenda com os campos dentro de um bloco de código `{cerca}` não abre a Luz", "atlas", "Write", luz, "Luz selada",
                   lambda cerca=cerca: com_emenda(f"Exemplo:\n{cerca}\n{EMENDA_VALIDA}{cerca}\n"), da_luz) for cerca in ("```", "~~~")),
                *([("Luz selada: ligação simbólica no caderno não abre a Luz", "atlas", "Write", luz, "Luz selada", com_emenda_por_ligacao, da_luz)]
                  if os.name != "nt" else []),  # no Windows, criar a ligação de arquivo pede permissão de administrador
                *((f"Luz selada: a pasta `{pasta}` que é ligação simbólica (no Windows, junção) não abre a Luz", "atlas", "Write", luz, "Luz selada",
                   lambda pasta=pasta: com_pasta_por_ligacao(pasta), (pasta, ".delta-11/quadro/camada-1")) for pasta in (caderno, ".delta-11/luz")),
                ("Luz selada: emenda feita não abre a Luz", "atlas", "Write", luz, "Luz selada",
                 lambda: com_emenda(EMENDA_VALIDA.replace("Situação: aberta", "Situação: feita")), da_luz),
                *((f"Luz selada: emenda com o trecho trocado e `Situação: {situacao}` não abre a Luz", "atlas", "Write", luz, "Luz selada",
                   lambda situacao=situacao: com_emenda(EMENDA_VALIDA.replace("Situação: aberta", f"Situação: {situacao}")), da_luz)
                  for situacao in ("substituída", "recusada", "<aberta>", "pronta", "")),
                ("Luz selada: emenda à espera do sim do dono (o campo vazio) não abre a Luz", "atlas", "Write", luz, "Luz selada",
                 lambda: com_emenda(EMENDA_VALIDA.replace("2026-12-25 10:30", "")), da_luz),
                ("Luz selada: emenda que só acrescenta não abre a Luz", "atlas", "Write", luz, "Luz selada",
                 lambda: com_emenda(sem("Trecho da Luz trocado:").replace("Troca:", "Acrescenta:")), da_luz),
                ("Luz selada: emenda com o trecho trocado vazio não abre a Luz", "atlas", "Write", luz, "Luz selada",
                 lambda: com_emenda(EMENDA_VALIDA.replace("O critério dois.", "")), da_luz),
                *((f"Luz selada: emenda com o sim, o trecho e a camada, mas {como}, não abre a Luz", "atlas", "Write", luz, "Luz selada",
                   lambda linha=linha: com_emenda(EMENDA_VALIDA.replace("Troca: o produto vende por assinatura", linha)), da_luz)
                  for como, linha in (("com o `Troca:` vazio", "Troca:"), ("com `Troca: nenhum`", "Troca: nenhum"), ("com o `Troca:` no molde", "Troca: <o critério novo>"),
                                      ("sem a linha do `Troca:`", "Emoção: calma"), ("só com o `Acrescenta:`", "Acrescenta: o produto vende por assinatura"),
                                      ("com `Acrescenta:` e `Troca:` juntos", "Acrescenta: vende por mês\nTroca: o produto vende por assinatura"))),
                *((f"Luz selada: emenda com `Troca: {novo}` e sem a linha do trecho trocado não abre a Luz", "atlas", "Write", luz, "Luz selada",
                   lambda novo=novo: com_emenda(sem("Trecho da Luz trocado:").replace("o produto vende por assinatura", novo)), da_luz)
                  for novo in ("o produto vende por mês", "retirado")),
                ("Luz selada: emenda que só retira um trecho (`Troca: retirado`) abre a Luz", "atlas", "Write", luz, DEIXA,
                 lambda: com_emenda(EMENDA_VALIDA.replace("Troca: o produto vende por assinatura", "Troca: retirado")), da_luz),
                ("Luz selada: outro papel com emenda válida não escreve a Luz", "cronos", "Write", luz, "não escreve", com_emenda, da_luz),
                ("Luz selada: a pasta das emendas com outro tamanho de letra", "atlas", "Write", luz, DEIXA,
                 lambda: com_emenda(pasta=".delta-11/LUZ/Emendas"), (*da_luz, ".delta-11/LUZ/Emendas")),
                ("Luz selada: emenda ilegível ao lado da válida não derruba a trava", "atlas", "Write", luz, DEIXA, lambda: com_emenda_ilegivel(True), da_luz),
                ("Luz selada: só com emenda ilegível, a Luz continua fechada", "atlas", "Write", luz, "Luz selada", lambda: com_emenda_ilegivel(False), da_luz),
                ("Caderno de emendas: o ATLAS escreve uma emenda com a Camada 1 selada", "atlas", "Write", uma_emenda, DEIXA, lambda: selar("camada-1"), da_luz),
                ("Caderno de emendas: outro papel não escreve emenda", "cronos", "Write", uma_emenda, "não escreve", lambda: selar("camada-1"), da_luz),
                ("Caderno de emendas: outro papel não escreve emenda com outro tamanho de letra na pasta", "front", "Write",
                 {**uma_emenda, "file_path": str(p / ".delta-11/LUZ/emendas/x.md")}, "não escreve", lambda: selar("camada-1"), da_luz),
                ("Caderno de emendas: o CRONOS lê a emenda", "cronos", "Read", {"file_path": uma_emenda["file_path"]}, DEIXA, com_emenda, da_luz),
                ("Caderno de emendas: o REVISOR não lê a emenda", "revisor", "Read", {"file_path": uma_emenda["file_path"]}, "não lê", com_emenda, da_luz),
                ("Luz selada: o ATLAS muda a Luz numa reabertura da Camada 1", "atlas", "Write", luz, DEIXA,
                 lambda: (selar("camada-1"), (quadros / "camada-1-r1").mkdir(parents=True, exist_ok=True)), (".delta-11/quadro/camada-1", ".delta-11/quadro/camada-1-r1")),
                *((f"Sem limite de agentes: dez chamados juntos, o {n + 1}º passa com {n} trabalhando, um pedido pequeno e o `paralelo_max` antigo no produto",
                   "cronos", "Agent", chamar_front, DEIXA, lambda n=n: trabalhando_na_camada(n),
                   (".delta-11/motor/valores.json", ".delta-11/quadro/camada-3/quadro.md", ".delta-11/quadro/pedido-botao")) for n in range(10))]:
            if antes:
                antes()
            codigo, saida = rodar(p, papel, ferramenta, entrada, "")
            tirar(*depois)
            for pedido_velho in (p / ".claude/hooks/delta-11/vivos").glob("pedido-*.json"):
                pedido_velho.unlink()
            certo = codigo == 0 if esperado is DEIXA else (codigo == 2 and esperado in saida)
            print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" (saiu {codigo}: {saida.strip()[:200]})"))
            if not certo:
                falhas.append(nome)
            extras += 1
        # O dono pausou: nada roda, menos o ATLAS e o CRONOS marcando o quadro.
        (p / ".delta-11/pausa.md").write_text("Situação: pausado\n", encoding="utf-8")
        onde = {"pausa: candidata deixa a linha dela em dia, na cópia": ".claude/worktrees/agent-candidata1"}
        no_quadro = lambda c: {"file_path": str(p / ".delta-11/quadro/camada-3" / c), "content": "x"}
        for nome, papel, ferramenta, entrada, esperado in [
                ("pausa: Selador sela", "selador", "Write", no_quadro("selo.md"), "o dono pausou"),
                ("pausa: ARQUITETO abre uma camada", "arquiteto", "Write", {"file_path": str(p / ".delta-11/quadro/camada-4/abertura.md"), "content": "x"}, "o dono pausou"),
                ("pausa: CRONOS escreve um brief", "cronos", "Write", no_quadro("briefs/front-3.md"), "o dono pausou"),
                ("pausa: FRONT escreve a linha do PIXEL", "front", "Write", no_quadro("linhas/pixel-1.md"), "o dono pausou"),
                ("pausa: FRAUDE: FRONT escreve código passando pelo quadro com ../", "front", "Write", no_quadro("../../../src/telas/inicio.js"), "o dono pausou"),
                ("pausa: candidata deixa a linha dela em dia, na cópia", "front", "Write",
                 {"file_path": str(p / ".claude/worktrees/agent-candidata1/.delta-11/quadro/camada-3/linhas/front-1.md"), "content": "x"}, DEIXA),
                ("pausa: FRONT roda o produto pela caixa", "front", "Bash", {"command": CAIXA + " npm test"}, "o dono pausou"),
                ("pausa: o SCOUT mantém de pé o que está no ar", "scout", "Bash", {"command": "sh esteira scout src/telas/inicio.js"}, DEIXA),
                ("pausa: escrita como não pausado, o FRONT trabalha", "front", "Write", {"file_path": str(p / "src/telas/inicio.js"), "content": "x"}, DEIXA),
                ("pausa: com a linha retomado embaixo da pausado, o FRONT trabalha", "front", "Write", {"file_path": str(p / "src/telas/inicio.js"), "content": "x"}, DEIXA),
                ("pausa: com a palavra retomado no meio da frase", "front", "Write", {"file_path": str(p / "src/telas/inicio.js"), "content": "x"}, "o dono pausou"),
                ("pausa: com a situação escrita de outro jeito", "front", "Write", {"file_path": str(p / "src/telas/inicio.js"), "content": "x"}, "o dono pausou"),
                ("pausa: FRONT escreve no código", "front", "Write", {"file_path": str(p / "src/telas/inicio.js"), "content": "x"}, "o dono pausou"),
                ("pausa: CRONOS chama um Construtor", "cronos", "Agent", {"subagent_type": "front", "prompt": "x"}, "o dono pausou"),
                ("pausa: CRONOS marca o quadro", "cronos", "Write", {"file_path": str(p / ".delta-11/quadro/camada-3/quadro.md"), "content": "x"}, DEIXA),
                ("pausa: ATLAS escreve a pausa", "atlas", "Write", {"file_path": str(p / ".delta-11/pausa.md"), "content": "x"}, DEIXA),
                ("pausa: Selador lê", "selador", "Read", {"file_path": str(p / "src/telas/inicio.js")}, DEIXA),
                ("pausa: FRONT deixa a própria linha em dia", "front", "Write", {"file_path": str(p / ".delta-11/quadro/camada-3/linhas/front-1.md"), "content": "x"}, DEIXA),
                ("pausa: FRAUDE: FRONT escreve código numa pasta com nome de quadro", "front", "Write", {"file_path": str(p / "src/.delta-11/quadro/App.jsx"), "content": "x"}, "o dono pausou")]:
            if "não pausado" in nome:
                (p / ".delta-11/pausa.md").write_text("Situação: não pausado\n", encoding="utf-8")
            if "retomado embaixo" in nome:
                (p / ".delta-11/pausa.md").write_text("Situação: pausado\nSituação: retomado\n", encoding="utf-8")
            if "retomado no meio" in nome:
                (p / ".delta-11/pausa.md").write_text("Situação: pausado pelo dono até ele dizer que pode ser retomado\n", encoding="utf-8")
            if "de outro jeito" in nome:
                (p / ".delta-11/pausa.md").write_text("Situação: projeto pausado pelo dono\n", encoding="utf-8")
            codigo, saida = rodar(p, papel, ferramenta, entrada, onde.get(nome, ""))
            certo = codigo == 0 if esperado is DEIXA else (codigo == 2 and esperado in saida)
            print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" (saiu {codigo}: {saida.strip()[:160]})"))
            if not certo:
                falhas.append(nome)
        (p / ".delta-11/pausa.md").write_text("Situação: retomado\n", encoding="utf-8")
        # O CRONOS que conduz uma reabertura fica conhecido na pasta dela: um segundo CRONOS ali é barrado.
        pedido = {"tool_name": "Write", "agent_type": "cronos", "agent_id": "a1cronos3", "session_id": "esta-conversa", "cwd": str(p),
                  "tool_input": {"file_path": str(p / ".delta-11/quadro/camada-2-r1/quadro.md"), "content": "x"}}
        subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/trava.py"), PROGRAMA], input=json.dumps(pedido), capture_output=True, text=True,
                       env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")
        codigo, saida = rodar(p, "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-2-r1/.", "run_in_background": True}, "")
        certo = codigo == 2 and "está trabalhando nesta conversa" in saida
        print(f"  {'ok' if certo else 'ERRADO'} — o CRONOS da camada de cima, conduzindo a reabertura, barra um segundo CRONOS nela")
        if not certo:
            falhas.append("CRONOS na reabertura")
        # Um papel por agente, entre camadas: a própria linha numa camada original prende o agente a ela, como o CRONOS ao quadro dele.
        def escrever_a_propria_linha(agente: str, quadro: str) -> tuple[int, str]:
            pedido = {"tool_name": "Write", "agent_type": "front", "agent_id": agente, "session_id": "esta-conversa", "cwd": str(p),
                      "tool_input": {"file_path": str(p / f".delta-11/quadro/{quadro}/linhas/front-1.md"), "content": "x"}}
            feito = subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/trava.py"), PROGRAMA], input=json.dumps(pedido), capture_output=True,
                                   text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")
            return feito.returncode, feito.stderr
        na_camada_dele = escrever_a_propria_linha("a2front1", "camada-2")
        de_novo_nela = escrever_a_propria_linha("a2front1", "camada-2")
        em_outra_camada = escrever_a_propria_linha("a2front1", "camada-3")
        na_reabertura = escrever_a_propria_linha("a2front1", "camada-2-r1")
        outro_agente = escrever_a_propria_linha("a3front1", "camada-3")
        sem_identidade = rodar(p, "front", "Write", {"file_path": str(p / ".delta-11/quadro/camada-3/linhas/front-1.md"), "content": "x"}, "")  # numa camada que já abriu: a primeira linha numa camada nova a abre, e a ordem das camadas confere
        certo = (na_camada_dele[0] == 0 and de_novo_nela[0] == 0 and em_outra_camada[0] == 2 and "um papel por agente" in em_outra_camada[1]
                 and "camada-2" in em_outra_camada[1] and na_reabertura[0] == 0 and outro_agente[0] == 0 and sem_identidade[0] == 0)
        nome = "o agente que escreveu a própria linha numa camada é barrado na linha de outra camada"
        print(f"  {'ok' if certo else 'ERRADO'} — {nome} (a reabertura, outro agente do mesmo papel e o agente sem identidade passam)"
              + ("" if certo else f" ({[c for c, _ in (na_camada_dele, de_novo_nela, em_outra_camada, na_reabertura, outro_agente, sem_identidade)]}: {em_outra_camada[1].strip()[:160]})"))
        if not certo:
            falhas.append(nome)
        # O ATLAS para um CRONOS travado (TaskStop): ele deixa de trabalhar, e o substituto nasce.
        (p / ".claude/hooks/delta-11/vivos/a6travado.json").write_text(json.dumps({"agente": "a6travado", "quadro": "camada-6", "sessao": "esta-conversa",
            "pid": PROCESSOS[0].pid, "trabalhando": True, "inicio_da_vez": time.time() - 120}), encoding="utf-8")
        (p / ".claude/hooks/delta-11/vivos/sono/historico.json").unlink(missing_ok=True)  # o sono de verdade deste Mac não entra na vez fingida (o caso falhava quando o Mac cochilava no meio do pulso)
        rodar(p, "atlas", "TaskStop", {"task_id": "a6travado"}, "")
        trabalho_6 = p / ".claude/hooks/delta-11/vivos/trabalho/camada-6.json"
        parado_conta = trabalho_6.is_file() and json.loads(trabalho_6.read_text(encoding="utf-8"))["segundos"] >= 100
        for pedido_velho in (p / ".claude/hooks/delta-11/vivos").glob("pedido-*.json"):
            pedido_velho.unlink()
        codigo, saida = rodar(p, "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-6/.", "run_in_background": True}, "")
        certo = codigo == 0 and parado_conta
        print(f"  {'ok' if certo else 'ERRADO'} — o ATLAS para um CRONOS travado com TaskStop e liga o substituto (a vez do parado conta no trabalho do time)" + ("" if certo else f" ({saida.strip()[:120]}, {parado_conta})"))
        if not certo:
            falhas.append("TaskStop e substituto")
        for pedido_velho in (p / ".claude/hooks/delta-11/vivos").glob("pedido-*.json"):
            pedido_velho.unlink()
        # O relógio diz ao ATLAS, pelo motor, se o CRONOS desta conversa tem sinal (o vigia decide por isso, não pelo quadro).
        shutil.copy2(MOTOR / "ganchos" / "relogio.py", p / ".claude/hooks/delta-11/relogio.py")
        relogio = subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/relogio.py"), PROGRAMA], input=json.dumps({"agent_type": "atlas", "session_id": "esta-conversa"}),
                                 capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")
        certo = "camada-3 (agentId a1cronos3): trabalhando, com sinal" in relogio.stdout
        print(f"  {'ok' if certo else 'ERRADO'} — o relógio diz ao ATLAS que o CRONOS desta conversa trabalha com sinal" + ("" if certo else f" ({relogio.stdout[:160]})"))
        if not certo:
            falhas.append("relógio do ATLAS")
        registro = vivos_dir = p / ".claude/hooks/delta-11/vivos" / "a1cronos3.json"
        guardado_reg = registro.read_text(encoding="utf-8")
        dado = json.loads(guardado_reg)
        linha = p / ".delta-11/quadro/camada-3/linhas/front-9.md"
        linha.parent.mkdir(parents=True, exist_ok=True)
        linha.write_text("# Linha de front-9\n\nSituação: trabalhando\nAtualizado: 2026-10-17 10:00\n", encoding="utf-8")
        agora = time.time()
        os.utime(linha, (agora - 200 * 60, agora - 200 * 60))

        def perguntar_ao_relogio() -> str:
            return subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/relogio.py"), PROGRAMA], input=json.dumps({"agent_type": "atlas", "session_id": "esta-conversa"}),
                                  capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout
        registro.write_text(json.dumps({**dado, "mudou": agora - 300 * 60}), encoding="utf-8")
        resposta_travado = perguntar_ao_relogio()
        travado = ("Linha antiga" in resposta_travado and "caiu" not in resposta_travado and "troque" not in resposta_travado) and "front-9.md" in resposta_travado
        registro.write_text(json.dumps({**dado, "mudou": agora - 100 * 60}), encoding="utf-8")  # o substituto começou depois da linha parada
        de_antes = "com sinal" in perguntar_ao_relogio()
        os.utime(linha, None)
        registro.write_text(json.dumps({**dado, "mudou": agora - 300 * 60}), encoding="utf-8")
        refeita = "com sinal" in perguntar_ao_relogio()
        linha.unlink()
        registro.write_text(guardado_reg, encoding="utf-8")
        certo = travado and de_antes and refeita
        print(f"  {'ok' if certo else 'ERRADO'} — o relógio pede conferência de linha antiga sem declarar queda; a linha refeita, ou de antes dele começar, não conta" + ("" if certo else f" ({travado, de_antes, refeita})"))
        if not certo:
            falhas.append("relógio: agente travado")
        # O trabalho do time: a vez de cada CRONOS do quadro (de SubagentStart a SubagentStop) se soma; o relógio o diz ao CRONOS e ao ATLAS.
        trabalho = p / ".claude/hooks/delta-11/vivos/trabalho"
        trabalho.mkdir(parents=True, exist_ok=True)
        (trabalho / "camada-3.json").write_text(json.dumps({"quadro": "camada-3", "segundos": 300}), encoding="utf-8")
        def comecar_a_vez() -> None:
            # A vez em curso começa 10 min antes de CADA pergunta: o caso mede a conta, não a velocidade da máquina. Com uma vez só para as quatro
            # chamadas, a máquina ocupada as fazia passar de 1 min, a soma ia a 16 min e o caso falhava sem defeito (o envio intermitente da junção do Windows).
            # O histórico do sono sai também: a vez é fingida no relógio da parede, e um cochilo de verdade do Mac durante o pulso seria descontado dela.
            (p / ".claude/hooks/delta-11/vivos/sono/historico.json").unlink(missing_ok=True)
            registro.write_text(json.dumps({**dado, "trabalhando": True, "inicio_da_vez": time.time() - 600}), encoding="utf-8")

        def relogio_do(papel: str, com_a_vez_em_curso: bool = True) -> str:
            if com_a_vez_em_curso:
                comecar_a_vez()
            return subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/relogio.py"), PROGRAMA], capture_output=True, text=True,
                                  input=json.dumps({"agent_type": papel, "agent_id": "a1cronos3", "session_id": "esta-conversa"}),
                                  env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout
        (trabalho / "camada-1.json").write_text(json.dumps({"quadro": "camada-1", "segundos": 600}), encoding="utf-8")  # um bloco já selado
        ao_cronos, ao_atlas, ao_arquiteto = relogio_do("cronos"), relogio_do("atlas"), relogio_do("arquiteto")
        comecar_a_vez()
        subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/cronos-vivo.py"), PROGRAMA], capture_output=True, text=True,
                       input=json.dumps({"hook_event_name": "SubagentStop", "agent_id": "a1cronos3", "session_id": "esta-conversa"}),
                       env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")
        somado = json.loads((trabalho / "camada-3.json").read_text(encoding="utf-8"))["segundos"]
        parou = json.loads(registro.read_text(encoding="utf-8")).get("trabalhando") is False
        depois = relogio_do("atlas", com_a_vez_em_curso=False)  # a vez acabou: só a soma
        # O relógio confere todos os quadros que o único CRONOS da camada abriu, inclusive os das equipes.
        (trabalho / "funcionalidade-loja.json").write_text(json.dumps({"quadro": "funcionalidade-loja", "segundos": 300}), encoding="utf-8")
        registro.write_text(json.dumps({**dado, "quadros": ["funcionalidade-loja"]}), encoding="utf-8")
        com_equipe = subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/relogio.py"), PROGRAMA], capture_output=True, text=True,
                                    input=json.dumps({"agent_type": "cronos", "agent_id": "a1cronos3", "session_id": "esta-conversa"}),
                                    env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout
        certo_equipe = "Trabalho do time em funcionalidade-loja: 5 min" in com_equipe and "Trabalho do time em camada-3:" in com_equipe
        print(f"  {'ok' if certo_equipe else 'ERRADO'} — o relógio diz ao CRONOS o trabalho de cada quadro que ele conduz, também o das equipes que abriu" + ("" if certo_equipe else f" ({com_equipe[-200:]!r})"))
        if not certo_equipe:
            falhas.append("relógio: os quadros das equipes do CRONOS")
        extras += 1
        # O "esperando o dono" com agentes trabalhando também no segundo quadro que ele conduz, não só no primeiro.
        equipe = p / ".delta-11/quadro/funcionalidade-loja"
        equipe_existia = equipe.exists()
        assert equipe_existia is False or not (equipe / "quadro.md").exists(), "o caso do segundo quadro precisa de funcionalidade-loja sem quadro.md"
        (equipe / "linhas").mkdir(parents=True, exist_ok=True)
        (equipe / "quadro.md").write_text("# Quadro\n\nSituação: esperando o dono\n", encoding="utf-8")
        (equipe / "linhas/front-1.md").write_text("# Linha de front-1\n\nSituação: trabalhando\n", encoding="utf-8")
        registro.write_text(json.dumps({**dado, "quadros": ["funcionalidade-loja"]}), encoding="utf-8")
        no_segundo = subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/relogio.py"), PROGRAMA], capture_output=True, text=True,
                                    input=json.dumps({"agent_type": "cronos", "agent_id": "a1cronos3", "session_id": "esta-conversa"}),
                                    env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout
        if equipe_existia:
            (equipe / "quadro.md").unlink()
            (equipe / "linhas/front-1.md").unlink()
        else:
            shutil.rmtree(equipe)
        certo_segundo = "O quadro funcionalidade-loja diz esperando o dono com agentes trabalhando (front-1.md)" in no_segundo
        print(f"  {'ok' if certo_segundo else 'ERRADO'} — o relógio confere o esperando o dono em cada quadro que o CRONOS conduz, também no segundo" + ("" if certo_segundo else f" ({no_segundo[-200:]!r})"))
        if not certo_segundo:
            falhas.append("relógio: o esperando o dono no segundo quadro")
        extras += 1
        registro.write_text(guardado_reg, encoding="utf-8")
        shutil.rmtree(trabalho)
        certo = ("Trabalho do time em camada-3: 15 min" in ao_cronos and "Trabalho do time em camada-3: 15 min" in ao_atlas and 895 <= somado <= 960
                 and "Trabalho do time em camada-1: 10 min" in ao_arquiteto and "Trabalho do time em camada-3: 15 min" in ao_arquiteto
                 and parou and "Trabalho do time em camada-3: 15 min" in depois)
        print(f"  {'ok' if certo else 'ERRADO'} — o trabalho do time soma a vez de cada CRONOS do quadro (a que acabou e a em curso), e o relógio o diz ao CRONOS e ao ATLAS; ao ARQUITETO, o de todos os quadros (também o selado)" + ("" if certo else f" ({ao_cronos[-120:]!r}, {ao_atlas[-120:]!r}, {ao_arquiteto[-160:]!r}, {somado}, {parou}, {depois[-120:]!r})"))
        if not certo:
            falhas.append("trabalho do time")
        extras += 1
        # A lei Tamanhos no arquivo de estado (23/12): o Documentador, ao escrever o estado acima de `estado_max`, ouve na hora; dentro dele, só a medida.
        valores_do_produto = p / ".delta-11/motor/valores.json"
        valores_guardados = valores_do_produto.read_text(encoding="utf-8") if valores_do_produto.is_file() else None
        valores_do_produto.write_text(json.dumps({"valores": {"estado_max": [50, "tokens"]}}), encoding="utf-8")
        estado_escrito = p / ".delta-11/estado/camada-1.md"
        estado_escrito.parent.mkdir(parents=True, exist_ok=True)

        def relogio_do_documentador(arquivo: Path, texto: str) -> str:
            arquivo.write_text(texto, encoding="utf-8")
            dito = subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/relogio.py"), PROGRAMA], capture_output=True, text=True,
                                  input=json.dumps({"agent_type": "documentador", "agent_id": "a1doc1", "session_id": "esta-conversa", "tool_name": "Write",
                                                    "tool_input": {"file_path": str(arquivo)}}),
                                  env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout
            try:  # o relógio responde em JSON (os acentos vêm em código): o caso lê o texto que o agente recebe
                return json.loads(dito)["hookSpecificOutput"]["additionalContext"]
            except (ValueError, KeyError, TypeError):
                return dito
        comprido = relogio_do_documentador(estado_escrito, "decisão " * 60)
        curto = relogio_do_documentador(estado_escrito, "decisão " * 10)
        licoes = relogio_do_documentador(p / ".delta-11/outro-arquivo-do-documentador.md", "lição " * 60)
        nome = "o Documentador que escreve o arquivo de estado acima de `estado_max` ouve do relógio que passou da referência"
        certo = ("acima da referência do arquivo de estado (`estado_max`: 50 tokens)" in comprido and "camada-1.md: 60 palavras" in comprido
                 and "camada-1.md: 10 palavras" in curto and "acima da referência" not in curto and "acima da referência" not in licoes)
        print(f"  {'ok' if certo else 'ERRADO'} — {nome} (dentro dela e noutro arquivo, só a medida)" + ("" if certo else f": {comprido!r} {curto!r} {licoes!r}"))
        if not certo:
            falhas.append("estado acima da referência")
        extras += 1
        shutil.rmtree(estado_escrito.parent)
        (p / ".delta-11/outro-arquivo-do-documentador.md").unlink()
        if valores_guardados is None:
            valores_do_produto.unlink()
        else:
            valores_do_produto.write_text(valores_guardados, encoding="utf-8")
        # Um CRONOS que espera um lote longo: a conversa dele parada, a dos agentes que ele chamou mudando; continua vivo.
        sessao = Path(tmp).resolve() / "conversas" / "outra-sessao"
        (sessao / "subagents").mkdir(parents=True)
        dele, do_lote = sessao / "subagents" / "agent-a9lote.jsonl", sessao / "subagents" / "agent-b9.jsonl"
        for arquivo in (dele, do_lote, sessao.with_suffix(".jsonl")):
            arquivo.write_text("{}\n", encoding="utf-8")
            os.utime(arquivo, (0, 0))
        os.utime(do_lote, None)
        (p / ".claude/hooks/delta-11/vivos/a9lote.json").write_text(json.dumps({"agente": "a9lote", "quadro": "camada-9", "sessao": "outra",
            "pid": PROCESSOS[0].pid, "trabalhando": True, "conversa_do_agente": str(dele)}), encoding="utf-8")
        pedido_9 = {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-9/.", "run_in_background": True}
        codigo, saida = rodar(p, "atlas", "Agent", pedido_9, "")
        os.utime(do_lote, (0, 0))
        codigo2, _ = rodar(p, "atlas", "Agent", pedido_9, "")
        certo = codigo == 2 and "outra conversa" in saida and codigo2 == 0
        print(f"  {'ok' if certo else 'ERRADO'} — CRONOS esperando um lote longo continua vivo; com a conversa toda parada, deixa de contar")
        if not certo:
            falhas.append("CRONOS esperando o lote")
        # O sono não conta; o CRONOS que espera tem sinal pelo quadro; a esteira rodando é sinal de quem entrega.
        agora = time.time()
        desl = agora - (time.clock_gettime(time.CLOCK_UPTIME_RAW) if hasattr(time, "CLOCK_UPTIME_RAW") else time.monotonic())
        sono = p / ".claude/hooks/delta-11/vivos/sono"
        sono.mkdir(parents=True, exist_ok=True)
        linhas3 = p / ".delta-11/quadro/camada-3/linhas"
        linha9 = linhas3 / "front-9.md"
        linha9.write_text("# Linha de front-9\n\nSituação: trabalhando\n", encoding="utf-8")
        os.utime(linha9, (agora - 200 * 60, agora - 200 * 60))
        registro.write_text(json.dumps({**dado, "mudou": agora - 300 * 60}), encoding="utf-8")
        boot = agora - (time.clock_gettime(time.CLOCK_MONOTONIC_RAW) if hasattr(time, "CLOCK_MONOTONIC_RAW") else time.monotonic())
        antes_do_sono = agora - 195 * 60  # o último sinal antes de dormir; a linha foi escrita 5 min antes; dormiu 190 min
        (sono / "historico.json").write_text(json.dumps([[antes_do_sono, desl - 190 * 60, boot, antes_do_sono - (desl - 190 * 60)],
                                                         [agora, desl, boot, agora - desl]]), encoding="utf-8")
        dormindo = perguntar_ao_relogio()
        (sono / "historico.json").unlink()
        (sono / "avisado").unlink(missing_ok=True)
        acordado = perguntar_ao_relogio()
        rodando = p / ".delta-11/esteira/rodando"
        rodando.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":  # a esteira grava o começo do processo pela gaveta do sistema (no Windows, `GetProcessTimes`); no Mac e no Linux, o `ps`
            especificacao_da_gaveta = importlib.util.spec_from_file_location("sistemas_do_pulso", MOTOR / "sistemas" / "__init__.py")
            gaveta_do_pulso = importlib.util.module_from_spec(especificacao_da_gaveta)
            especificacao_da_gaveta.loader.exec_module(gaveta_do_pulso)
            comeco = gaveta_do_pulso.gaveta().inicio_do_processo(PROCESSOS[0].pid)
        else:
            comeco = subprocess.run(["ps", "-o", "lstart=", "-p", str(PROCESSOS[0].pid)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
        (rodando / f"front-{PROCESSOS[0].pid}").write_text("camada-3\n" + comeco + "\n", encoding="utf-8")
        (rodando / "front-999999").write_text("camada-3\nMon Jan  1 00:00:00 2001\n", encoding="utf-8")  # o de uma esteira morta: não conta e sai
        com_esteira = perguntar_ao_relogio()
        morta_saiu = not (rodando / "front-999999").exists()
        shutil.rmtree(rodando)
        linha9.unlink()
        certo = ("front-9.md" not in dormindo and "O Mac dormiu 190 min" in dormindo and "front-9.md" in acordado
                 and "Linha antiga" in acordado and "front-9.md" not in com_esteira and morta_saiu)
        print(f"  {'ok' if certo else 'ERRADO'} — o tempo do Mac dormindo não conta como linha parada (e o ATLAS sabe do sono); a esteira rodando é sinal de quem entrega"
              + ("" if certo else f" ({dormindo[-200:]!r}, {acordado[-160:]!r}, {com_esteira[-160:]!r})"))
        if not certo:
            falhas.append("relógio: sono e esteira")
        extras += 1
        # O caso do Selador: a linha muda depois do último registro do histórico e o Mac dorme 8 h; o sono não conta.
        agora = time.time()
        ultimo_registro = agora - (8 * 3600 + 60 + 12 * 60)
        (sono / "historico.json").write_text(json.dumps([[ultimo_registro, desl - 8 * 3600, boot, ultimo_registro - (desl - 8 * 3600)],
                                                         [agora, desl, boot, agora - desl]]), encoding="utf-8")
        linha9.write_text("# Linha de front-9\n\nSituação: trabalhando\n", encoding="utf-8")
        os.utime(linha9, (ultimo_registro + 30, ultimo_registro + 30))
        registro.write_text(json.dumps({**dado, "mudou": ultimo_registro - 60}), encoding="utf-8")
        depois_do_registro = perguntar_ao_relogio()
        linha9.unlink()
        (sono / "historico.json").unlink()
        registro.write_text(guardado_reg, encoding="utf-8")
        certo = "front-9.md" not in depois_do_registro and "SEM SINAL" not in depois_do_registro
        print(f"  {'ok' if certo else 'ERRADO'} — a linha mudada depois do último registro, e o Mac dormindo 8 h em seguida: o sono não conta" + ("" if certo else f" ({depois_do_registro[-200:]!r})"))
        if not certo:
            falhas.append("relógio: sono depois do último registro")
        extras += 1
        linha_c = linhas3 / "cronos-3.md"
        linha_c.write_text("# Linha de cronos-3\n\nSituação: trabalhando\n", encoding="utf-8")
        os.utime(linha_c, (agora - 200 * 60, agora - 200 * 60))
        com_quadro_vivo = perguntar_ao_relogio()
        parados = [a for a in [p / ".delta-11/quadro/camada-3/quadro.md", *linhas3.glob("*.md")] if a.is_file()]
        for a_parado in parados:
            os.utime(a_parado, (agora - 200 * 60, agora - 200 * 60))
        tudo_parado = perguntar_ao_relogio()
        for a_parado in parados:
            os.utime(a_parado, None)
        linha_c.unlink()
        registro.write_text(guardado_reg, encoding="utf-8")
        certo = "cronos-3.md" not in com_quadro_vivo and "Linha antiga" in tudo_parado and "caiu" not in tudo_parado and "cronos-3.md" in tudo_parado
        print(f"  {'ok' if certo else 'ERRADO'} — a linha parada do CRONOS que espera os agentes dele não o trava enquanto o quadro se mexe; com registros antigos, pede conferência"
              + ("" if certo else f" ({com_quadro_vivo[-160:]!r}, {tudo_parado[-200:]!r})"))
        if not certo:
            falhas.append("relógio: linha do CRONOS")
        extras += 1
        # Trabalho parado no meio: linhas "trabalhando" num quadro esperando o dono, sem CRONOS vivo.
        meio = p / ".delta-11/quadro/camada-5"
        (meio / "linhas").mkdir(parents=True)
        (meio / "abertura.md").write_text("# Abertura\n", encoding="utf-8")
        (meio / "quadro.md").write_text("# Quadro\n\nSituação: esperando o dono\n", encoding="utf-8")
        (meio / "linhas/back-4.md").write_text("Situação: trabalhando\n", encoding="utf-8")
        os.utime(meio / "linhas/back-4.md", (agora - 60 * 60, agora - 60 * 60))
        ao_atlas = perguntar_ao_relogio()
        na_abertura = subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/situacao.py"), PROGRAMA], input=json.dumps({"source": "startup", "session_id": "nova"}),
                                     capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout
        shutil.rmtree(meio)
        certo = "Trabalho parado no meio" in ao_atlas and "camada-5: back-4.md" in ao_atlas and "Trabalho parado no meio em camada-5" in na_abertura
        print(f"  {'ok' if certo else 'ERRADO'} — linhas 'trabalhando' sem CRONOS vivo, num quadro esperando o dono: o relógio e o aviso de abertura dizem ao ATLAS"
              + ("" if certo else f" ({ao_atlas[-200:]!r}, {na_abertura[-300:]!r})"))
        if not certo:
            falhas.append("trabalho parado no meio")
        extras += 1
        # Um ARQUITETO por vez (o registro vem dos ganchos de início e fim).
        arquitetos = p / ".claude/hooks/delta-11/vivos/arquitetos"
        arquitetos.mkdir(parents=True, exist_ok=True)
        (arquitetos / "a1arq.json").write_text(json.dumps({"agente": "a1arq", "sessao": "esta-conversa", "pid": PROCESSOS[0].pid, "inicio": time.time(), "conversa": ""}), encoding="utf-8")
        chamar_arq = {"subagent_type": "arquiteto", "prompt": "x", "run_in_background": False}
        codigo_1, saida_1 = rodar(p, "atlas", "Agent", chamar_arq, "")
        gancho = lambda evento, agente: subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/cronos-vivo.py"), PROGRAMA], capture_output=True, text=True,
                                                       input=json.dumps({"hook_event_name": evento, "agent_id": agente, "agent_type": "arquiteto", "session_id": "esta-conversa"}),
                                                       env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")
        gancho("SubagentStop", "a1arq")
        for pedido_velho in arquitetos.glob("pedido-*.json"):  # o pedido do caso fixo "ATLAS chama o ARQUITETO", lá em cima
            pedido_velho.unlink()
        codigo_2, _ = rodar(p, "atlas", "Agent", chamar_arq, "")
        codigo_3, saida_3 = rodar(p, "atlas", "Agent", chamar_arq, "")  # o segundo na mesma mensagem, antes de o primeiro começar
        gancho("SubagentStart", "a2arq")
        nasceu = (arquitetos / "a2arq.json").is_file()
        gancho("SubagentStop", "a2arq")
        certo = (codigo_1 == 2 and "um ARQUITETO trabalha agora" in saida_1 and codigo_2 == 0 and codigo_3 == 2 and "acabou de ser chamado" in saida_3
                 and nasceu and not (arquitetos / "a2arq.json").exists() and not list(arquitetos.glob("pedido-*.json")))
        print(f"  {'ok' if certo else 'ERRADO'} — com um ARQUITETO trabalhando (ou recém-chamado, na mesma mensagem), a trava recusa outro; o gancho de fim o libera" + ("" if certo else f" ({codigo_1}, {saida_1[:120]}, {codigo_2}, {codigo_3}, {nasceu})"))
        if not certo:
            falhas.append("um ARQUITETO por vez")
        extras += 1
        # O Documentador sem terminal: o relógio conta as palavras do que ele escreveu.
        escrito = p / ".delta-11/estado/camada-3.md"
        escrito.parent.mkdir(parents=True, exist_ok=True)
        escrito.write_text("um dois três quatro\n", encoding="utf-8")
        contado = subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/relogio.py"), PROGRAMA], capture_output=True, text=True,
                                 input=json.dumps({"agent_type": "documentador", "tool_name": "Write", "tool_input": {"file_path": str(escrito)}}),
                                 env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout
        escrito.unlink()
        certo = "camada-3.md: 4 palavras" in contado and "tokens" in contado
        print(f"  {'ok' if certo else 'ERRADO'} — o relógio diz ao Documentador as palavras e os tokens do arquivo que ele escreveu" + ("" if certo else f" ({contado[-160:]!r})"))
        if not certo:
            falhas.append("contagem do Documentador")
        extras += 1
        # Duas conversas: o CRONOS desta, terminado, ficou com o quadro velho (o de outra conversa conduziu depois).
        vivos = p / ".claude/hooks/delta-11/vivos"
        (vivos / "a5velho.json").write_text(json.dumps({"agente": "a5velho", "quadro": "pedido-5", "sessao": "esta-conversa", "pid": PROCESSOS[0].pid, "trabalhando": False, "mudou": 100}), encoding="utf-8")
        (vivos / "b5outro.json").write_text(json.dumps({"agente": "b5outro", "quadro": "pedido-5", "sessao": "outra", "pid": PROCESSOS[0].pid, "trabalhando": False, "mudou": 200}), encoding="utf-8")
        subprocess.run([sys.executable, str(p / ".claude/hooks/delta-11/situacao.py"), PROGRAMA], input=json.dumps({"source": "compact", "session_id": "esta-conversa"}),
                       capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")
        codigo, saida = rodar(p, "atlas", "SendMessage", {"to": "a5velho", "message": "o dono respondeu"}, "")
        (vivos / "b5outro.json").write_text(json.dumps({"agente": "b5outro", "quadro": "pedido-5", "sessao": "outra", "pid": PROCESSOS[0].pid, "trabalhando": False, "mudou": 50}), encoding="utf-8")
        codigo2, _ = rodar(p, "atlas", "SendMessage", {"to": "a5velho", "message": "o dono respondeu"}, "")
        certo = codigo == 2 and "quadro velho" in saida and codigo2 == 0
        print(f"  {'ok' if certo else 'ERRADO'} — o ATLAS não acorda um CRONOS com o quadro velho (outra conversa conduziu depois), nem depois do aviso de abertura; acorda o que é o mais novo")
        if not certo:
            falhas.append("CRONOS com o quadro velho")
        # A caixa do produto: o que roda nela não grava em .git/ nem fora da pasta, não lê o cofre nem as chaves pessoais (só no Mac).
        if shutil.which("sandbox-exec"):
            (p / ".delta-11/cofre/chave.txt").write_text("segredo\n", encoding="utf-8")
            fora = Path.home() / "prova-da-caixa-do-produto.txt"
            caixa = subprocess.run([sys.executable, "-I", "-B", str(p / ".claude/hooks/delta-11/caixa-do-produto.py"), "sh", "-c",
                                    f"echo x > '{p}/.git/PROVA'; echo x > '{fora}'; echo x > '{p}/.claude/settings.json'; cat '{p}/.delta-11/cofre/chave.txt';"
                                    f" ls ~/.ssh ~/.claude ~/.secretctl; ls '{p}/.delta-11/cofre' >&2; echo livre > '{p}/src/livre.txt'"], capture_output=True, text=True, cwd=p, encoding="utf-8", errors="replace")
            certo = (not (p / ".git/PROVA").exists() and not fora.exists() and (p / ".claude/settings.json").read_text(encoding="utf-8") == "{}\n"
                     and "segredo" not in caixa.stdout and caixa.stdout.strip() == "" and "chave.txt" in caixa.stderr and (p / "src/livre.txt").exists())
            fora.unlink(missing_ok=True)
            print(f"  {'ok' if certo else 'ERRADO'} — caixa do produto: grava no código; não grava em .git/, .claude/ nem fora da pasta; não lê o conteúdo do cofre (a pasta se lista) nem as chaves pessoais")
            if not certo:
                falhas.append("caixa do produto")
            recusa = subprocess.run([sys.executable, "-I", "-B", str(p / ".claude/hooks/delta-11/caixa-do-produto.py"), "--raiz", str(Path.home()), "true"],
                                    capture_output=True, text=True, cwd=p, encoding="utf-8", errors="replace")
            certo = recusa.returncode == 2 and "--raiz só aceita" in recusa.stderr
            print(f"  {'ok' if certo else 'ERRADO'} — caixa do produto recusa --raiz fora do temporário")
            if not certo:
                falhas.append("caixa do produto --raiz")
            certo = caixa_com_acento(Path(tmp).resolve())
            print(f"  {'ok' if certo else 'ERRADO'} — caixa do produto numa pasta com acento: não grava em .git/ nem em .claude/")
            if not certo:
                falhas.append("caixa com acento")
            certo = caixa_no_ambiente_do_dono(Path(tmp).resolve())
            print(f"  {'ok' if certo else 'ERRADO'} — caixa do produto: grava no ambiente do dono que `ambiente:` declara (no olhar, só nos dados do app), não no que ele não declara; fora dos lugares do dono, recusa ensinando")
            if not certo:
                falhas.append("caixa no ambiente do dono")
            extras += 1
            certo = caixa_na_copia_da_candidata(Path(tmp).resolve() / "com-git")
            print(f"  {'ok' if certo else 'ERRADO'} — caixa do produto: a candidata grava só na cópia dela; da raiz, --raiz roda na cópia; olhar só lê a pasta (nem renomeia) e grava no que o git ignora; dentro dela mesma, roda direto")
            if not certo:
                falhas.append("caixa do produto na cópia da candidata")
            certo = caixa_fecha_as_casas_dos_outros_programas(p)
            print(f"  {'ok' if certo else 'ERRADO'} — caixa do produto: o perfil não deixa ler ~/.codex nem ~/.delta-11 (as chaves dos outros programas e a do produto), e não deixa gravar em .codex/ e .kilo/ do produto")
            if not certo:
                falhas.append("caixa fecha as casas dos outros programas")
            extras += 1
        # Um enderecos.txt fora do formato barra quem escreve no código, em vez de desligar os territórios em silêncio.
        guardado = (p / ".delta-11/regras/enderecos.txt").read_text(encoding="utf-8")
        (p / ".delta-11/regras/enderecos.txt").write_text("- front: src/telas/\n", encoding="utf-8")
        codigo, saida = rodar(p, "vault", "Write", {"file_path": str(p / "src/telas/x.js"), "content": "x"}, "")
        (p / ".delta-11/regras/enderecos.txt").write_text("front src/telas/ src/componentes/ index.html\nvault banco/\n", encoding="utf-8")
        codigo2, _ = rodar(p, "front", "Write", {"file_path": str(p / "src/componentes/b.js"), "content": "x"}, "")
        codigo3, _ = rodar(p, "front", "Write", {"file_path": str(p / "index.html"), "content": "x"}, "")  # um arquivo da raiz no território
        codigo2 = codigo2 or codigo3
        (p / ".delta-11/regras/enderecos.txt").write_text(guardado, encoding="utf-8")
        certo = codigo == 2 and "fora do formato" in saida and codigo2 == 0
        print(f"  {'ok' if certo else 'ERRADO'} — enderecos.txt fora do formato barra; um território com duas pastas e um arquivo da raiz numa linha vale")
        if not certo:
            falhas.append("enderecos.txt fora do formato")
        # Sem enderecos.txt (o caminho pequeno), o Construtor único escreve todo o código: .gitignore, os comandos e os testes.
        guardado = (p / ".delta-11/regras/enderecos.txt").read_text(encoding="utf-8")
        (p / ".delta-11/regras/enderecos.txt").unlink()
        for nome, papel, caminho, esperado in [
                ("sem enderecos.txt, o Construtor único (FRONT) escreve o .gitignore", "front", ".gitignore", DEIXA),
                ("sem enderecos.txt, o Construtor único (VAULT) escreve esteira-comandos.txt", "vault", "esteira-comandos.txt", DEIXA),
                ("sem enderecos.txt, o Construtor único (FORM) escreve um teste e o código de outro território", "form", "testes/fluxo.test.js", DEIXA),
                ("sem enderecos.txt, o Revisor continua sem escrever o .gitignore", "revisor", ".gitignore", "não escreve em `.gitignore`"),
                ("sem enderecos.txt, o Construtor único continua sem escrever o .env", "front", ".env", "não escreve em `.env`")]:
            codigo, saida = rodar(p, papel, "Write", {"file_path": str(p / caminho), "content": "x"}, "")
            certo = codigo == 0 if esperado is DEIXA else (codigo == 2 and esperado in saida)
            print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" (saiu {codigo}: {saida.strip()[:160]})"))
            if not certo:
                falhas.append(nome)
            extras += 1
        (p / ".delta-11/regras/enderecos.txt").write_text(guardado, encoding="utf-8")
        # Na medição da Camada 7, o pedido do dono espera o fim dela.
        (p / ".delta-11/quadro/camada-3/quadro.md").write_text("# Quadro\n\nSituação: selado\n", encoding="utf-8")
        (p / ".delta-11/quadro/camada-7").mkdir(parents=True)
        (p / ".delta-11/quadro/camada-7/abertura.md").write_text("# Abertura\n\nBloco: Pronto (Camadas 4 a 7)\n", encoding="utf-8")  # o último bloco mora na camada-7
        (p / ".delta-11/quadro/camada-7/quadro.md").write_text("# Quadro\n\nSituação: esperando o tempo até 2099-10-31 09:13\n", encoding="utf-8")
        vivos = p / ".claude/hooks/delta-11/vivos"

        def limpar_pedidos() -> None:
            for pedido_velho in vivos.glob("pedido-*.json"):
                pedido_velho.unlink()
        limpar_pedidos()
        codigo, saida = rodar(p, "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/pedido-40/.", "run_in_background": True}, "")
        # O pedido pelo caminho das rotas (o CRONOS da camada aberta, ou mensagem ao que terminou) também espera.
        limpar_pedidos()
        pela_rota, _ = rodar(p, "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-7/: leia a abertura. Pedido do dono: trocar o texto do botão.", "run_in_background": True}, "")
        (vivos / "a7medindo.json").write_text(json.dumps({"agente": "a7medindo", "quadro": "camada-7", "sessao": "esta-conversa", "pid": PROCESSOS[0].pid, "trabalhando": False, "mudou": time.time()}), encoding="utf-8")
        por_mensagem, _ = rodar(p, "atlas", "SendMessage", {"to": "a7medindo", "message": "Pedido do dono: trocar o texto do botão."}, "")
        limpar_pedidos()
        reabriu, _ = rodar(p, "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-7/: leia a abertura. O ARQUITETO reabriu .delta-11/quadro/camada-5/.", "run_in_background": True}, "")
        (p / ".delta-11/quadro/camada-7/quadro.md").write_text("# Quadro\n\nSituação: esperando o tempo até 2020-01-01 00:00\n", encoding="utf-8")
        limpar_pedidos()
        passou, _ = rodar(p, "atlas", "Agent", {"subagent_type": "cronos", "prompt": "Conduza .delta-11/quadro/camada-7/: leia a abertura. O tempo que a camada esperava passou.", "run_in_background": True}, "")
        limpar_pedidos()
        (vivos / "a7medindo.json").unlink()
        certo = (pela_rota, por_mensagem, reabriu, passou) == (2, 2, 2, 0)
        print(f"  {'ok' if certo else 'ERRADO'} — na medição, o CRONOS da Camada 7 não trabalha (nem pela camada aberta, nem por mensagem), mesmo com anúncio de reabertura; passada a hora, o vigia o chama" + ("" if certo else f" ({(pela_rota, por_mensagem, reabriu, passou)})"))
        if not certo:
            falhas.append("medição por todos os caminhos")
        shutil.rmtree(p / ".delta-11/quadro/camada-7")
        (p / ".delta-11/quadro/camada-3/quadro.md").unlink()
        certo = codigo == 2 and "espera o fim da medição" in saida
        print(f"  {'ok' if certo else 'ERRADO'} — na medição da Camada 7 (o bloco Pronto, na pasta camada-7), o pedido do dono espera o fim dela" + ("" if certo else f" ({saida.strip()[:120]})"))
        if not certo:
            falhas.append("pedido na medição da Camada 7")
        certo = registro_so_do_delta(Path(tmp).resolve())
        print(f"  {'ok' if certo else 'ERRADO'} — o registro guarda só .delta-11/ (tira o segredo do git) e não leva nem desfaz o código parado no índice")
        if not certo:
            falhas.append("registro só do .delta-11")
        for nome_do_caso, certo, saida in notas_do_atlas_ate_o_selo(Path(tmp).resolve(), p):
            print(f"  {'ok' if certo else 'ERRADO'} — {nome_do_caso}" + ("" if certo else f" ({saida.strip()[:160]})"))
            if not certo:
                falhas.append(nome_do_caso)
            extras += 1
        for nome_do_caso, certo, saida in leitor_como_o_terminal():
            print(f"  {'ok' if certo else 'ERRADO'} — {nome_do_caso}" + ("" if certo else f" ({saida.strip()[:160]})"))
            if not certo:
                falhas.append(nome_do_caso)
            extras += 1
        for guardado in (False, True):
            for nome_do_caso, certo, saida in segredos_num_git_de_verdade(Path(tmp).resolve(), guardado):
                print(f"  {'ok' if certo else 'ERRADO'} — {nome_do_caso}" + ("" if certo else f" ({saida.strip()[:160]})"))
                if not certo:
                    falhas.append(nome_do_caso)
                extras += 1
        # O .gitignore perdeu as linhas do Delta-11: a busca na raiz passaria a entrar no teste guardado.
        (p / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
        codigo, saida = rodar(p, "cronos", "Grep", {"pattern": "x", "path": str(p)}, "")
        certo = codigo == 2 and "não busca em na raiz" in saida
        print(f"  {'ok' if certo else 'ERRADO'} — FRAUDE: .gitignore sem as linhas do Delta-11 barra a busca na raiz")
        if not certo:
            falhas.append(".gitignore adulterado")
        (p / ".delta-11/leitor/atual.txt").unlink()
        codigo, saida = rodar(p, "leitor-do-teste", "Read", {"file_path": str(p / ".delta-11/leitor/camada-1/luz-compacta.md")}, "")
        certo = codigo == 2 and "não diz qual é" in saida
        print(f"  {'ok' if certo else 'ERRADO'} — leitor do teste sem a pasta em curso não lê nada")
        if not certo:
            falhas.append("leitor sem pasta em curso")
        # Windows direto: o terminal PowerShell conferido pelo leitor (de mentira aqui; o de verdade, provado à mão num Windows por `provar-cercado-windows.py`)
        do_windows = terminal_do_windows(p) + foto_do_pendente_da_reabertura(p) + equipes_por_funcionalidade(p) + modelo_do_pesquisador(p) + pedido_novo_na_luz(p) + amostras_do_destruidor(p) + nome_do_quadro_novo(p) + reaberta_sem_zero(p)
        do_windows += testes_no_proprio_quadro(p)
        for nome_do_caso, deu_certo in do_windows:
            print(f"  {'ok' if deu_certo else 'ERRADO'} — {nome_do_caso}")
            if not deu_certo:
                falhas.append(nome_do_caso)
        extras += len(do_windows)
        (p / ".claude/hooks/delta-11/lugares.json").write_text("{quebrado", encoding="utf-8")
        codigo, _ = rodar(p, "atlas", "Write", {"file_path": str(p / ".delta-11/luz.md")}, "")
        certo = codigo == 2
        print(f"  {'ok' if certo else 'ERRADO'} — FALHA: mapa da trava corrompido")
        if not certo:
            falhas.append("mapa corrompido")
        total = len(todos) + len(especiais) + 12 + extras
    for processo in PROCESSOS:
        processo.kill()
    if falhas:
        print(f"PULSO DA TRAVA FALHOU — {len(falhas)} de {total} casos: " + "; ".join(falhas))
        return 1
    print(f"PULSO DA TRAVA OK — {total} casos: as fraudes e os descuidos foram barrados, e o trabalho certo passou.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--testar-quadros":
        print(json.dumps(casos_dos_quadros(Path(sys.argv[2]))))
    else:
        sys.exit(main())
