#!/usr/bin/env python3
"""Pulso da conferência por programa (ganchos/conferencia.py): num produto de mentira, cada verificação acerta o que vê.

Roda: python3 -I 03-motor/ferramentas/testar-conferencia.py   (sai 0 se todos os casos acertam)
"""
from __future__ import annotations

import shutil
import atexit
import contextlib
import importlib.util
import io
import random
import stat
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

MOTOR = Path(__file__).resolve().parent.parent
especificacao = importlib.util.spec_from_file_location("conferencia", MOTOR / "ganchos" / "conferencia.py")
conferencia = importlib.util.module_from_spec(especificacao)
especificacao.loader.exec_module(conferencia)

erros: list[str] = []


def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
    print(("  ok — " if certo else "  ERRADO — ") + nome + ("" if certo else f" ({detalhe})"))
    if not certo:
        erros.append(nome)


# o fim do relato de uma entrega que entrou: a esteira diz o commit antes do veredito
ENTREGA_QUE_ENTROU = "commit aaaaaaaaaa (Esteira: entrou)\nENTROU\n"


def escrever(raiz: Path, rel: str, texto: str) -> None:
    alvo = raiz / rel
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(texto, encoding="utf-8")


def produto() -> Path:
    raiz = Path(tempfile.mkdtemp(prefix="pulso-conferencia-"))
    atexit.register(shutil.rmtree, raiz, True)  # a pasta do pulso sai no fim, passe ou falhe
    subprocess.run(["git", "init", "-q", str(raiz)], check=True)
    escrever(raiz, ".delta-11/motor/modelos/tamanho.md", "| Regras | Até `regras_pequeno_max` (20 palavras): x |\n")
    escrever(raiz, ".delta-11/quadro/camada-2/abertura.md", "# Abertura\n\nAberta: 2026-11-27 15:04. Tamanho: pequeno.\n")
    escrever(raiz, ".delta-11/quadro/camada-2/quadro.md", "| a | b | 2026-11-27 15:05 | 2026-11-27 15:06 | feito |\n")
    escrever(raiz, ".delta-11/quadro/camada-3/abertura.md", "# Abertura\n\nAberta: 2026-11-27 16:00. Tamanho: pequeno.\n")
    escrever(raiz, ".delta-11/regras/regras.md", "uma regra curta do produto\n")
    escrever(raiz, ".delta-11/regras/enderecos.txt", "engine logica/\nvault dados/\n")
    escrever(raiz, "logica/x.py", "x = 1\n")
    escrever(raiz, ".delta-11/esteira/back-2026-11-27-151000-001.log", ENTREGA_QUE_ENTROU)
    escrever(raiz, ".delta-11/esteira/shield-2026-11-27-151200-001.log", "RECUSOU: teste vermelho: FAILED\n")
    escrever(raiz, ".delta-11/esteira/front-2026-11-27-161000-001.log", ENTREGA_QUE_ENTROU)  # já é da Camada 3
    subprocess.run(["git", "-C", str(raiz), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(raiz), "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "x"], check=True)
    return raiz



# Os casos do arquivo de estado e do teste do fruto: o rascunho do estado, a comparação do estado com o quadro, o PESOU MAIS,
# os tamanhos (FALTA), o "sem depois" (só aviso) e o recorte do teste do fruto (`olhar fruto <N>`) para as 7 camadas.
import time
import json
import os
import re

REGRAS = MOTOR.parent / "02-regras"
CONFERENCIA = MOTOR / "ganchos" / "conferencia.py"
MODELO_DO_FRUTO = REGRAS / "modelos" / "testes-do-fruto.md"
SEM_GIT = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def git(raiz: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(raiz), *args], capture_output=True, env=SEM_GIT, check=True)


def rodar_a_conferencia(raiz: Path, *args: str) -> tuple[int, str]:
    feito = subprocess.run([sys.executable, "-I", "-B", str(CONFERENCIA), *args], cwd=raiz, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return feito.returncode, feito.stdout


def produto_de_mentira(base: Path, *, com_git: bool = True) -> Path:
    raiz = base / "produto"
    raiz.mkdir()
    if com_git:
        git(raiz, "init", "-q")
        git(raiz, "config", "user.email", "teste@exemplo")
        git(raiz, "config", "user.name", "teste")
    valores = {"valores": {"palavras_por_pagina": [500, "palavras"], "luz_max": [20, "palavras"], "regras_produto_max": [1, "páginas"],
                           "brief_max": [10, "palavras"]}, "palavras_proibidas": ["para depois", "backlog"]}
    escrever(raiz, ".delta-11/motor/valores.json", json.dumps(valores))
    escrever(raiz, ".delta-11/luz.md", "uma Luz curta\n")
    escrever(raiz, ".delta-11/regras/enderecos.txt", "front src/\n")
    escrever(raiz, ".delta-11/regras/codigo.md", "regras curtas\n")
    escrever(raiz, ".delta-11/quadro/camada-1/abertura.md", "# Abertura\n")
    escrever(raiz, ".delta-11/quadro/camada-2/abertura.md", "# Abertura\n\nAberta: 2026-11-27 15:04. Tamanho: pequeno.\n")
    escrever(raiz, ".delta-11/esteira/shield-2026-11-27-151200-001.log", "RECUSOU: teste vermelho: FAILED\n")  # a Camada 2 pede o vermelho recusado
    escrever(raiz, ".delta-11/quadro/camada-2/quadro.md", "# Quadro\n\n| quem | situação |\n|---|---|\n| front | encerrado |\n")
    escrever(raiz, ".delta-11/quadro/camada-2/linhas/selador-1.md", "Situação: encerrado\nSELADO\n")
    escrever(raiz, "src/app.js", "ok\n")
    escrever(raiz, ".gitignore", ".delta-11/\n")
    if com_git:
        git(raiz, "add", "-A")
        git(raiz, "commit", "-q", "-m", "o produto")
    return raiz


def casos_da_conferencia(base: Path) -> list[tuple[str, bool, str]]:
    raiz = produto_de_mentira(base)
    resultados = []

    codigo, saida = rodar_a_conferencia(raiz, "--rascunho-do-estado", "camada-2")
    certo = (codigo == 0 and "rascunho montado por programa" in saida and "front src/" in saida and "SELADO" in saida
             and "Assinado: (Documentador)" in saida and "## Decidido não fazer" in saida)
    resultados.append(("o rascunho do estado sai só com os fatos (territórios, selo) e os espaços do Documentador", certo, saida))

    _, saida = rodar_a_conferencia(raiz, "camada-2")
    certo = ("OK: a Luz com" in saida and "OK: as regras do produto com" in saida
             and "OK: nenhuma palavra de deixar para depois" in saida and "OK: nada do produto ficou na pasta" in saida)
    resultados.append(("com tudo dentro do limite, a Luz, as regras e o \"sem depois\" saem OK", certo, saida))

    escrever(raiz, ".delta-11/estado/camada-2.md", "# Estado\nsó o que entrou\n")
    _, saida = rodar_a_conferencia(raiz, "camada-2")
    certo = ("FALTA: o arquivo de estado sem o decidido não fazer" in saida and "FALTA: o arquivo de estado sem o critério" in saida
             and "FALTA: o arquivo de estado sem a assinatura do Documentador" in saida)
    resultados.append(("o estado sem o decidido não fazer, sem o critério e sem a assinatura: três FALTA", certo, saida))

    escrever(raiz, ".delta-11/estado/camada-2.md", "# Estado\nDecidido não fazer: nada\nCritério da próxima: a Luz\nAssinado: Documentador\n")
    codigo, saida = rodar_a_conferencia(raiz, "camada-2")
    certo = "OK: o arquivo de estado tem o decidido não fazer" in saida and "OK: o arquivo de estado tem a assinatura do Documentador" in saida and codigo == 0
    resultados.append(("o estado completo e assinado sai OK, e a conferência termina sem FALTA", certo, saida))

    escrever(raiz, ".delta-11/quadro/camada-1/linhas/cronos-1.md", "pouco\n")
    escrever(raiz, ".delta-11/quadro/camada-2/linhas/cronos-1.md", " ".join(["palavra"] * 80) + "\n")
    _, saida = rodar_a_conferencia(raiz, "camada-2")
    resultados.append(("a camada que escreveu mais texto de processo que a anterior recebe o PESOU MAIS (só informa)", "INFORMA: PESOU MAIS" in saida, saida))

    escrever(raiz, ".delta-11/luz.md", " ".join(["luz"] * 40) + "\n")
    escrever(raiz, ".delta-11/regras/codigo.md", " ".join(["regra"] * 520) + "\n")
    escrever(raiz, ".delta-11/quadro/camada-2/briefs/front-1.md", " ".join(["ordem"] * 30) + "\n")
    codigo, saida = rodar_a_conferencia(raiz, "camada-2")
    certo = (codigo == 1 and "INFORMA: a Luz com 40 palavras" in saida and "FALTA: as regras do produto com 520 palavras (limite `regras_produto_max`: 500)" in saida
             and "FALTA: brief acima de `brief_max`" in saida and "front-1.md" in saida)
    resultados.append(("as regras e o brief acima do limite saem FALTA, a conferência termina com erro, e a Luz, fora da Camada 1, só INFORMA", certo, saida))

    # o tamanho das regras segue o modelo do tamanho (relato do aluno do Linux, 22/12): no grande, `brief_max` por parte; no médio, no todo
    abertura_pequena = (raiz / ".delta-11/quadro/camada-2/abertura.md").read_text(encoding="utf-8")
    escrever(raiz, ".delta-11/luz.md", "uma Luz curta\n")
    shutil.rmtree(raiz / ".delta-11/quadro/camada-2/briefs")
    escrever(raiz, ".delta-11/quadro/camada-2/abertura.md", "# Abertura\n\nAberta: 2026-11-27 15:04. Tamanho: grande.\n")
    for nome in ("codigo", "dados", "telas"):
        escrever(raiz, f".delta-11/regras/{nome}.md", " ".join(["regra"] * 9) + "\n")
    codigo, saida = rodar_a_conferencia(raiz, "camada-2")
    certo = (codigo == 0 and "OK: a parte codigo.md das regras do produto grande com 9 palavras" in saida
             and "OK: a parte telas.md" in saida and "regras_produto_max" not in saida)
    resultados.append(("no grande, três partes dentro de `brief_max` cada uma passam, mesmo somando mais que um brief", certo, saida))

    escrever(raiz, ".delta-11/regras/dados.md", " ".join(["regra"] * 12) + "\n")
    codigo, saida = rodar_a_conferencia(raiz, "camada-2")
    certo = codigo == 1 and "FALTA: a parte dados.md das regras do produto grande com 12 palavras (limite `brief_max` por parte: 10)" in saida
    resultados.append(("no grande, a parte acima de `brief_max` sai FALTA, com o nome dela", certo, saida))

    escrever(raiz, ".delta-11/quadro/camada-2/abertura.md", "# Abertura\n\nAberta: 2026-11-27 15:04. Tamanho: médio.\n")
    codigo, saida = rodar_a_conferencia(raiz, "camada-2")
    certo = codigo == 1 and "FALTA: as regras do produto médio com 30 palavras (limite `brief_max`: 10)" in saida
    resultados.append(("no médio, as regras somadas acima de `brief_max` saem FALTA", certo, saida))

    for nome in ("dados", "telas"):
        (raiz / f".delta-11/regras/{nome}.md").unlink()
    escrever(raiz, ".delta-11/regras/codigo.md", " ".join(["regra"] * 520) + "\n")
    escrever(raiz, ".delta-11/quadro/camada-2/abertura.md", abertura_pequena)
    escrever(raiz, ".delta-11/quadro/camada-2/briefs/front-1.md", " ".join(["ordem"] * 30) + "\n")

    escrever(raiz, ".delta-11/quadro/camada-2/linhas/front-1.md", "Situação: encerrado\nIsso fica para depois.\n")
    escrever(raiz, ".delta-11/luz.md", "uma Luz curta\n")
    escrever(raiz, ".delta-11/regras/codigo.md", "regras curtas\n")
    shutil.rmtree(raiz / ".delta-11/quadro/camada-2/briefs")
    codigo, saida = rodar_a_conferencia(raiz, "camada-2")
    certo = codigo == 0 and "INFORMA: palavra de deixar para depois" in saida and "'para depois' em .delta-11/quadro/camada-2/linhas/front-1.md" in saida
    resultados.append(("a palavra de deixar para depois só INFORMA (não é um dos seis casos que bloqueiam o selo)", certo, saida))

    (raiz / ".delta-11/motor/valores.json").unlink()
    _, saida = rodar_a_conferencia(raiz, "camada-2")
    resultados.append(("sem o valores.json, a conferência avisa que os tamanhos não foram conferidos", "sem .delta-11/motor/valores.json" in saida, saida))
    return resultados


LUZ_COM_A_CARA = ("# Luz\n3. **A prova de uso:** a confeiteira cadastra a encomenda do bolo de cenoura e vê o prazo de entrega.\n"
                  "6. **O tipo e o prazo:** site ou aplicativo na internet; prazo de um mês.\n"
                  "11. **A cara do produto:** a direção escolhida é `.delta-11/luz/amostras/clara/`.\n")
FLUXO = ('`inicio` — "Nova encomenda" → `encomenda`\n`encomenda` — "Voltar" → `inicio`\n'
         '`encomenda` — "Pagar" → fora: o pagamento do cartão\n')
TELAS_JSON = {"telas": [{"nome": "inicio", "endereco": "/", "tem_de_aparecer": ["Encomendas de hoje"]},
                        {"nome": "encomenda", "endereco": "/encomenda", "tem_de_aparecer": ["Bolo de cenoura"]}],
              "ligacoes": [{"origem": "inicio", "texto": "Nova encomenda", "destino": "encomenda"},
                           {"origem": "encomenda", "texto": "Voltar", "destino": "inicio"},
                           {"origem": "encomenda", "texto": "Pagar", "fora": "o pagamento do cartão"}],
              "tarefas": [{"tarefa": "Cadastrar uma encomenda", "de": "inicio", "ate": "encomenda"}]}


TELAS_NO_CODIGO = ('export const Inicio = () => <main data-tela="inicio"><h1>Encomendas de hoje</h1></main>;\n'
                   "export const Encomenda = () => <main data-tela={'encomenda'}><h1>Bolo de cenoura</h1></main>;\n")


def direcao(raiz: Path, nome: str) -> None:
    """Uma direção da Camada 1 feita como cópia da base pronta: o projeto e as telas marcadas no código."""
    pasta = f".delta-11/luz/amostras/{nome}"
    escrever(raiz, f"{pasta}/package.json", '{"name": "produto"}\n')
    escrever(raiz, f"{pasta}/src/telas/Telas.tsx", TELAS_NO_CODIGO)
    escrever(raiz, f"{pasta}/index.html", f"<head>{LINK_DO_SORTEIO}</head><div id=\"raiz\"></div>\n")
    tirar_as_fotos(raiz, nome)


LINK_DO_SORTEIO = '<link href="https://fonts.googleapis.com/css2?family=Fraunces&family=Manrope" rel="stylesheet">'


def tirar_as_fotos(raiz: Path, nome: str, telas: tuple = ("inicio", "encomenda")) -> None:
    """As fotos de cada tela da direção, como `npm run capturas` as grava, mais novas que o código dela."""
    pasta = raiz / f".delta-11/luz/amostras/{nome}"
    depois = max(a.stat().st_mtime for a in (pasta / "src").rglob("*") if a.is_file()) + 10
    for tela in telas:
        for onde in ("computador", "celular"):
            foto = pasta / f"test-results/capturas/{tela}-{onde}.png"
            escrever(raiz, foto.relative_to(raiz).as_posix(), "png")
            os.utime(foto, (depois, depois))


def direcao_solta(raiz: Path, nome: str) -> None:
    """Uma direção de um tipo sem base pronta: páginas soltas, que abrem por `inicio.html`."""
    shutil.rmtree(raiz / f".delta-11/luz/amostras/{nome}", ignore_errors=True)
    pasta = f".delta-11/luz/amostras/{nome}"
    escrever(raiz, f"{pasta}/inicio.html", f'<head>{LINK_DO_SORTEIO}</head><h1>Encomendas de hoje</h1><a href="encomenda.html">Nova encomenda</a>\n')
    escrever(raiz, f"{pasta}/encomenda.html", '<h1>Bolo de cenoura</h1><p>Prazo: sexta</p><a href="inicio.html">Voltar</a>\n')


RODADAS = ("# Rodadas\n\n- Pergunta: qual jeito a confeiteira entende sem ajuda?\n\n## O que o produto faz\n\n"
           "- Cadastrar uma encomenda (coração)\n- Ver as encomendas da semana\n- Marcar uma encomenda como entregue\n\n## Notas\n\n"
           + "".join(f"- {d}: design 8, originalidade 8, acabamento 8, funcionamento 9 — a hierarquia segura a tela\n" for d in ("clara", "escura", "colorida")))
SORTEIO = ("# Sorteio das direções\n\n"
           + "".join(f"- {d}: estilo editorial de revista · paleta terracota (#B5532E, #F2C14E, #FBF6EE, #2B2118) · fontes Fraunces + Manrope · "
                     "disposição lista em cartões\n" for d in ("clara", "escura", "colorida")))


def produto_com_tela(base: Path, nome: str) -> Path:
    """Um produto com tela completo e certo: a cara e três direções, cópias da base, com a instalação única ao lado (Camada 1); a
    Experiência com tarefas e fluxo e a direção escolhida já no código, com as telas marcadas (Camada 2); o tests/telas.json igual
    e as fotos da versão que entrou por último (Camada 3)."""
    raiz = base / nome
    raiz.mkdir()
    git(raiz, "init", "-q")
    git(raiz, "config", "user.email", "teste@exemplo")
    git(raiz, "config", "user.name", "teste")
    valores = {"valores": {"palavras_por_pagina": [500, "palavras"]}}
    escrever(raiz, ".delta-11/motor/valores.json", json.dumps(valores))
    escrever(raiz, ".gitignore", ".delta-11/esteira/\ntest-results/\n")
    for camada in "123":
        escrever(raiz, f".delta-11/quadro/camada-{camada}/abertura.md", f"# Abertura\n\nAberta: 2026-12-0{camada} 10:00.\n")
    escrever(raiz, ".delta-11/luz.md", LUZ_COM_A_CARA)
    escrever(raiz, ".delta-11/luz/amostras/package.json", '{"name": "amostras"}\n')
    escrever(raiz, ".delta-11/luz/amostras/node_modules/react/package.json", '{"name": "react"}\n')
    escrever(raiz, ".delta-11/luz/amostras/rodadas.md", RODADAS)
    escrever(raiz, ".delta-11/luz/amostras/sorteio.md", SORTEIO)
    for nome_da_direcao in ("clara", "escura", "colorida"):
        direcao(raiz, nome_da_direcao)
    escrever(raiz, ".delta-11/experiencia/tarefas.md", "# Tarefas\n\n- Cadastrar uma encomenda: de `inicio` até `encomenda`, no máximo 2 cliques.\n")
    escrever(raiz, ".delta-11/experiencia/fluxo.md", "# Fluxo\n\n" + FLUXO)
    escrever(raiz, "tests/telas.json", json.dumps(TELAS_JSON, ensure_ascii=False))
    escrever(raiz, "src/telas/Telas.tsx", TELAS_NO_CODIGO)
    escrever(raiz, "src/aparencia/tema.css", "html { scrollbar-color: var(--color-linha) transparent; }\n")
    git(raiz, "add", "-A")
    git(raiz, "commit", "-q", "-m", "front: src/telas/Telas.tsx\n\nEsteira: entrou")
    fotos = ".delta-11/esteira/capturas"
    for tela in ("inicio", "encomenda"):
        for onde in ("computador", "celular"):
            escrever(raiz, f"{fotos}/{tela}-{onde}.png", "png")
    escrever(raiz, f"{fotos}/versao.txt", conferencia.versao_do_codigo(raiz, "HEAD") + "\n")
    escrever(raiz, f"{fotos}/cliques-1.json", json.dumps({"tarefa": "Cadastrar uma encomenda", "cliques": 1}))
    return raiz


def experiencia(raiz: Path, quadro: str) -> str:
    return "\n".join(conferencia.conferir_a_experiencia(raiz, quadro))


def sem_falta(texto: str) -> bool:
    return "FALTA" not in texto


def casos_da_experiencia(base: Path) -> list[tuple[str, bool, str]]:
    """O pulso da cerca da Experiência : o produto certo passa, e cada quebra plantada dá FALTA, também na
    camada aberta antes da atualização que trouxe a regra (05/12); e as camadas que já passaram são conferidas pelas regras de agora."""
    resultados = []
    def caso(nome: str, mudar, quadro: str, esperado: str, certo_sem_falta: bool = False) -> None:
        raiz = produto_com_tela(base, f"tela-{len(resultados):02d}")
        mudar(raiz)
        saida = experiencia(raiz, quadro)
        certo = (esperado in saida) and (sem_falta(saida) if certo_sem_falta else True)
        resultados.append((nome, certo, saida))

    caso("produto com tela certo, Camada 1: a cara e as três direções (a pasta da instalação não conta) saem OK, sem FALTA", lambda r: None,
         "camada-1", "OK: 3 direção(ões) prontas para o dono abrir", True)
    caso("produto com tela certo, Camada 2: as tarefas, o fluxo e as telas marcadas no código saem OK, sem FALTA", lambda r: None, "camada-2",
         "OK: as 2 tela(s) do fluxo estão marcadas no código do produto.", True)
    caso("produto com tela certo, Camada 3: telas.json igual e as fotos da última versão saem OK, sem FALTA", lambda r: None, "camada-3",
         "OK: cada tela tem a foto no computador e no celular, da versão que entrou por último.", True)
    caso("uma Luz de site sem a cara: FALTA", lambda r: escrever(r, ".delta-11/luz.md", "# Luz\n6. **O tipo e o prazo:** site.\n"), "camada-1",
         "FALTA: a Luz de um produto com tela sem a seção")
    caso("Camada 2: a direção escolhida não entrou no código (tela do fluxo sem a marca): FALTA", lambda r: escrever(r, "src/telas/Telas.tsx",
         'export const Inicio = () => <main data-tela="inicio" />;\n'), "camada-2",
         "FALTA: telas do fluxo sem a marca `data-tela` no código do produto (`src/`): encomenda.")
    caso("direção escolhida de páginas soltas (tipo sem base pronta): na Camada 2 a marca no código ainda não é cobrada",
         lambda r: (direcao_solta(r, "clara"), shutil.rmtree(r / "src")), "camada-2", "OK: o fluxo liga 2 tela(s)", True)
    foto = "INFORMA" if os.name == "nt" else "FALTA"  # no Windows a foto ainda só informa (conferencia.conferir_as_fotos)
    caso(f"uma tela sem foto: {foto}", lambda r: (r / ".delta-11/esteira/capturas/inicio-celular.png").unlink(), "camada-3",
         f"{foto}: foto ausente em .delta-11/esteira/capturas/: inicio-celular.png (o teste das telas grava")
    def codigo_novo(r: Path) -> None:
        escrever(r, "src/telas/Telas.tsx", TELAS_NO_CODIGO + "// mudou\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "front: src/telas/Telas.tsx\n\nEsteira: entrou")
    caso(f"foto de outra versão (entrou código depois dela): {foto}", codigo_novo, "camada-3", f"{foto}: as fotos de .delta-11/esteira/capturas/ são de outra versão")
    def so_o_registro(r: Path) -> None:
        escrever(r, ".delta-11/registro/nota.md", "uma nota\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "registro do Delta-11\n\nEsteira: entrou")
    caso("o registro do time gravado depois das fotos não muda a versão (sem contar .delta-11/): OK", so_o_registro, "camada-3",
         "OK: cada tela tem a foto no computador e no celular", True)
    caso("fluxo sem fluxo.md: FALTA", lambda r: (r / ".delta-11/experiencia/fluxo.md").unlink(), "camada-2",
         "FALTA: a Experiência sem .delta-11/experiencia/fluxo.md")
    caso("tarefa que cita uma tela fora do fluxo: FALTA", lambda r: escrever(r, ".delta-11/experiencia/tarefas.md",
         "- Cadastrar uma encomenda: de `inicio` até `perdida`, no máximo 2 cliques.\n"), "camada-2",
         "FALTA: tarefas.md cita telas que não estão no fluxo: perdida.")
    caso("linha do fluxo fora do formato fixo: FALTA", lambda r: escrever(r, ".delta-11/experiencia/fluxo.md", FLUXO + "`inicio` — Ajuda → `ajuda`\n"),
         "camada-2", "FALTA: fluxo.md com linha fora do formato fixo")
    def clique_errado(r: Path) -> None:
        dados = json.loads(json.dumps(TELAS_JSON))
        dados["ligacoes"][0]["destino"] = "inicio"
        escrever(r, "tests/telas.json", json.dumps(dados, ensure_ascii=False))
    caso("telas.json com um clique que não leva ao destino do fluxo: FALTA", clique_errado, "camada-3",
         "FALTA: as ligações de tests/telas.json diferentes das de fluxo.md")
    caso("tarefa sem o número de cliques: FALTA", lambda r: escrever(r, ".delta-11/experiencia/tarefas.md", "- Cadastrar uma encomenda, bem rápido.\n"),
         "camada-2", "FALTA: tarefas.md com item fora do formato")
    def tela_calada(r: Path) -> None:
        dados = json.loads(json.dumps(TELAS_JSON))
        dados["telas"][1]["tem_de_aparecer"] = []
        escrever(r, "tests/telas.json", json.dumps(dados, ensure_ascii=False))
    caso("telas.json com uma tela sem texto que tem de aparecer: FALTA", tela_calada, "camada-3",
         "FALTA: telas de tests/telas.json sem nenhum texto em \"tem_de_aparecer\" (o teste o procura na tela): encomenda.")
    caso("direção da base sem nenhuma tela marcada: FALTA", lambda r: escrever(r, ".delta-11/luz/amostras/clara/src/telas/Telas.tsx",
         "export const Inicio = () => <main><h1>Encomendas de hoje</h1></main>;\n"), "camada-1",
         "FALTA: a direção clara sem nenhuma tela marcada com `data-tela` em `src/`")
    caso("direção de páginas soltas certa, ao lado das da base: OK", lambda r: direcao_solta(r, "clara"), "camada-1",
         "OK: 3 direção(ões) prontas para o dono abrir", True)
    caso("direção de páginas soltas com tela que nenhum link alcança: FALTA", lambda r: (direcao_solta(r, "clara"),
         escrever(r, ".delta-11/luz/amostras/clara/solta.html", "<p>encomenda</p>\n")),
         "camada-1", "FALTA: na direção clara, telas que nenhum link alcança a partir de `inicio.html`: solta.html.")
    caso("direção de páginas soltas com link para uma tela que não existe: FALTA", lambda r: (direcao_solta(r, "clara"),
         escrever(r, ".delta-11/luz/amostras/clara/encomenda.html", '<h1>Bolo de cenoura</h1><a href="pagar.html">Pagar</a><a href="inicio.html">Voltar</a>\n')),
         "camada-1", "FALTA: na direção clara, links que levam a tela que não existe: encomenda.html → pagar.html.")
    caso("direção de páginas soltas sem `inicio.html`: FALTA", lambda r: (direcao_solta(r, "clara"), (r / ".delta-11/luz/amostras/clara/inicio.html").unlink()),
         "camada-1", "FALTA: a direção clara sem `inicio.html`")
    caso("direção sem ficha nem palavras do exemplo: OK (a Luz é livre; só o resultado é conferido)", lambda r: (escrever(r,
         ".delta-11/luz/amostras/escura/src/telas/Telas.tsx", 'export const Painel = () => <main data-tela="painel">Painel</main>;\n'),
         tirar_as_fotos(r, "escura", ("painel",))), "camada-1",
         "OK: 3 direção(ões) prontas", True)
    caso("rodadas.md sem a lista do que o produto faz: FALTA (o pedido ao PIXEL fica livre para encolher)", lambda r: escrever(r,
         ".delta-11/luz/amostras/rodadas.md", "# Rodadas\n\n- Pergunta: qual jeito?\n"), "camada-1",
         "FALTA: `.delta-11/luz/amostras/rodadas.md` sem a seção `## O que o produto faz`")
    caso("lista do que o produto faz sem a linha do coração: FALTA", lambda r: escrever(r, ".delta-11/luz/amostras/rodadas.md",
         RODADAS.replace(" (coração)", "")), "camada-1", "nenhuma linha marcada `(coração)`")
    caso("lista do que o produto faz vazia: FALTA", lambda r: escrever(r, ".delta-11/luz/amostras/rodadas.md",
         "# Rodadas\n\n## O que o produto faz\n\n(a escrever)\n"), "camada-1", "a seção `## O que o produto faz` de `rodadas.md` está vazia")
    caso("só duas direções: FALTA, o mínimo é três", lambda r: shutil.rmtree(r / ".delta-11/luz/amostras/colorida"),
         "camada-1", "FALTA: 2 direção(ões) na amostra; o dono escolhe entre pelo menos 3")
    def mistura(r: Path) -> None:  # a mistura que o dono pede não se sorteia: o ATLAS escreve o pedido no lugar; a avaliação vale igual
        direcao(r, "mistura")
        escrever(r, ".delta-11/luz/amostras/sorteio.md", SORTEIO + "- mistura: pedida pelo dono — as cores da clara na disposição da escura\n")
        escrever(r, ".delta-11/luz/amostras/rodadas.md", RODADAS + "- mistura: design 8, originalidade 7, acabamento 8, funcionamento 9 — junta bem as duas\n")
    caso("a mistura ou mais opções que o dono pede, numa pasta nova (a mistura com o pedido do dono no lugar do sorteio): OK", mistura, "camada-1",
         "OK: 4 direção(ões) prontas", True)
    caso("tarefa acima do máximo de cliques: ACHADO (informa)", lambda r: escrever(r, ".delta-11/esteira/capturas/cliques-1.json",
         json.dumps({"tarefa": "Cadastrar uma encomenda", "cliques": 3})), "camada-3", "INFORMA: ACHADO — a tarefa \"Cadastrar uma encomenda\" levou 3 cliques")
    def subiu(r: Path) -> None:
        escrever(r, ".delta-11/esteira/capturas/anterior/cliques-1.json", json.dumps({"tarefa": "Cadastrar uma encomenda", "cliques": 0}))
    caso("tarefa que subiu de cliques em relação à entrega anterior: ACHADO (informa)", subiu, "camada-3", "subiu de 0 para 1 cliques")
    def camada_atualizada(r: Path) -> None:  # o projeto que estava no meio quando a regra chegou (antes, só INFORMA)
        (r / ".delta-11/experiencia/fluxo.md").unlink()
        escrever(r, ".delta-11/luz/amostras/clara/src/telas/Telas.tsx", "export const Inicio = () => <main />;\n")
    caso("05/12: toda regra vale inteira, também para a camada aberta antes da atualização que a trouxe (FALTA, não INFORMA)", camada_atualizada,
         "camada-2", "FALTA: a Experiência sem .delta-11/experiencia/fluxo.md")
    caso("05/12: na Camada 1, a direção sem tela marcada falta, também no projeto que estava no meio", camada_atualizada, "camada-1",
         "FALTA: a direção clara sem nenhuma tela marcada")
    caso("05/12: a Camada 1 sem nenhum protótipo falta (antes, sem a pasta das direções, nada era dito)",
         lambda r: [shutil.rmtree(d) for d in (r / ".delta-11/luz/amostras").iterdir() if d.is_dir() and d.name != "node_modules"],
         "camada-1", "FALTA: 0 direção(ões) na amostra")
    # 12/12 — as fotos: a mensagem diz de onde elas vêm e quais nomes procura (o teste das telas, `capturas:`, `<tela>-computador.png`/`<tela>-celular.png`).
    # As fotos que a esteira achatou de uma subpasta (os arquivos soltos em `capturas/`, com a `versao.txt` da versão que entrou por último) dão OK
    # no caso "Camada 3 certa" acima.
    caso(f"12/12 sem fotos da esteira (sem `versao.txt`): {foto}, e a mensagem diz que elas vêm do teste das telas (a linha `capturas:` de esteira-comandos.txt)",
         lambda r: (r / ".delta-11/esteira/capturas/versao.txt").unlink(), "camada-3",
         f"{foto}: sem as fotos da esteira em .delta-11/esteira/capturas/: elas vêm só do teste das telas (a linha `capturas:` de esteira-comandos.txt)")
    caso(f"12/12 foto ausente: {foto}, com o nome da que falta e os nomes que o teste das telas grava (`<tela>-computador.png`, `<tela>-celular.png`)",
         lambda r: (r / ".delta-11/esteira/capturas/encomenda-computador.png").unlink(), "camada-3",
         "encomenda-computador.png (o teste das telas grava `<tela>-computador.png` e `<tela>-celular.png` em `test-results/capturas/`")
    # 12/12 — as fotos de ESTADO: o teste das telas tira também `<tela>-<estado>-computador.png` e `-celular.png` de cada estado que `tests/telas.json` declara;
    # a conferência cobra essas fotos como cobra as das telas.
    def com_o_estado_vazio(r: Path, fotos: tuple = ("computador", "celular")) -> None:
        dados = json.loads(json.dumps(TELAS_JSON))
        dados["telas"][1]["estados"] = [{"nome": "vazio", "endereco": "/encomenda?vazio=1"}]
        escrever(r, "tests/telas.json", json.dumps(dados, ensure_ascii=False))
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "shield: tests/telas.json\n\nEsteira: entrou")
        escrever(r, ".delta-11/esteira/capturas/versao.txt", globals()["conferencia"].versao_do_codigo(r, "HEAD") + "\n")  # as fotos são da versão que entrou por último (o módulo; `conferencia` é outra coisa mais abaixo, aqui dentro)
        for onde in fotos:
            escrever(r, f".delta-11/esteira/capturas/encomenda-vazio-{onde}.png", "png")
    caso("12/12 com um estado declarado em `tests/telas.json` e todas as fotos (a da tela e a do estado, no computador e no celular): OK, sem FALTA",
         com_o_estado_vazio, "camada-3", "OK: cada estado de tela declarado em tests/telas.json tem a foto no computador e no celular.", True)
    caso(f"12/12 com um estado declarado e a foto dele no celular ausente: {foto}, com o nome da que falta",
         lambda r: com_o_estado_vazio(r, ("computador",)), "camada-3", f"{foto}: foto de estado ausente em .delta-11/esteira/capturas/: encomenda-vazio-celular.png")
    caso(f"12/12 com um estado declarado e as duas fotos dele ausentes: {foto}, com o nome das duas",
         lambda r: com_o_estado_vazio(r, ()), "camada-3", "encomenda-vazio-computador.png, encomenda-vazio-celular.png")
    raiz_sem_estados = produto_com_tela(base, f"tela-{len(resultados):02d}")
    saida_sem_estados = experiencia(raiz_sem_estados, "camada-3")
    resultados.append(("12/12 sem estados declarados (`tests/telas.json` sem `estados`) a conferência diz o mesmo de antes: nada sobre estado",
                       "OK: cada tela tem a foto no computador e no celular" in saida_sem_estados and "estado" not in saida_sem_estados.lower().replace("tests/telas.json igual", "") and sem_falta(saida_sem_estados), saida_sem_estados))
    # 12/12 — o dono que já chega com o visual decidido: com as duas linhas da Luz certas e UMA direção montada, o mínimo de `direcoes_min` não falta.
    palavras_do_dono = 'Confirmada pelo dono: "ficou do jeito que eu queria"'

    def com_a_cara_do_dono(linha_da_cara: str, linha_confirmada: str = palavras_do_dono, so_a_clara: bool = True, arquivos: tuple = ()):
        def mudar(r: Path) -> None:
            if so_a_clara:
                for sobra in ("escura", "colorida"):
                    shutil.rmtree(r / ".delta-11/luz/amostras" / sobra)
            for relativo, texto in arquivos:
                if relativo.endswith("/"):
                    (r / relativo).mkdir(parents=True, exist_ok=True)
                else:
                    escrever(r, relativo, texto)
            luz = r / ".delta-11/luz.md"
            luz.write_text(luz.read_text(encoding="utf-8") + "".join(l + "\n" for l in (linha_da_cara, linha_confirmada) if l), encoding="utf-8")
        return mudar
    caso("12/12 a cara trazida pelo dono em `referencias/` (existe, não está vazia) e confirmada por ele, com UMA direção montada: sem FALTA do mínimo, e diz que uma direção basta",
         com_a_cara_do_dono("Cara trazida pelo dono: referencias/marca/", arquivos=(("referencias/marca/logo.png", "png"),)), "camada-1",
         "INFORMA: uma direção basta: a cara trazida pelo dono (referencias/marca/), montada e confirmada por ele na Luz.", True)
    caso("12/12 as duas linhas em negrito, como o resto da Luz: uma direção basta",
         com_a_cara_do_dono("**Cara trazida pelo dono:** referencias/marca/", '**Confirmada pelo dono:** "ficou do jeito que eu queria"',
                            arquivos=(("referencias/marca/logo.png", "png"),)), "camada-1", "INFORMA: uma direção basta", True)
    caso("12/12 a cara trazida pelo dono é um arquivo, escrito entre crases, com `./` na frente: uma direção basta",
         com_a_cara_do_dono("- Cara trazida pelo dono: `./referencias/desenho.png`", arquivos=(("referencias/desenho.png", "png"),)), "camada-1",
         "INFORMA: uma direção basta: a cara trazida pelo dono (./referencias/desenho.png)", True)

    def sem_a_excecao(nome: str, mudar, esperado: str = "FALTA: 1 direção(ões) na amostra; o dono escolhe entre pelo menos 3") -> None:
        """A exceção do dono não vale: volta o mínimo de sempre (FALTA) e a conferência não diz que uma direção basta."""
        raiz = produto_com_tela(base, f"dono-{len(resultados):02d}")
        mudar(raiz)
        saida = experiencia(raiz, "camada-1")
        resultados.append((nome, esperado in saida and "uma direção basta" not in saida, saida))
    sem_a_excecao("12/12 sem a linha `Confirmada pelo dono:`, a cara trazida não basta: FALTA o mínimo",
                  com_a_cara_do_dono("Cara trazida pelo dono: referencias/marca/", "", arquivos=(("referencias/marca/logo.png", "png"),)))
    sem_a_excecao("12/12 confirmada com o texto do modelo (`\"<as palavras dele>\"`, com o sinal `<`): FALTA o mínimo",
                  com_a_cara_do_dono("Cara trazida pelo dono: referencias/marca/", 'Confirmada pelo dono: "<as palavras dele>"', arquivos=(("referencias/marca/logo.png", "png"),)))
    sem_a_excecao("12/12 confirmada com menos de 3 letras (`\"ok\"`): FALTA o mínimo",
                  com_a_cara_do_dono("Cara trazida pelo dono: referencias/marca/", 'Confirmada pelo dono: "ok"', arquivos=(("referencias/marca/logo.png", "png"),)))
    sem_a_excecao("12/12 o caminho da cara trazida não existe: FALTA o mínimo", com_a_cara_do_dono("Cara trazida pelo dono: referencias/nao-existe/"))
    sem_a_excecao("12/12 o caminho da cara trazida é uma pasta vazia: FALTA o mínimo",
                  com_a_cara_do_dono("Cara trazida pelo dono: referencias/vazia/", arquivos=(("referencias/vazia/", ""),)))
    sem_a_excecao("12/12 o caminho da cara trazida fica fora de `referencias/` (`src/`, que existe e não está vazio): FALTA o mínimo",
                  com_a_cara_do_dono("Cara trazida pelo dono: src/telas/"))
    sem_a_excecao("12/12 a cara trazida aponta a pasta das amostras, que é o time quem monta (a exceção viraria um jeito de pular os protótipos): FALTA o mínimo",
                  com_a_cara_do_dono("Cara trazida pelo dono: .delta-11/luz/amostras/clara/"))
    sem_a_excecao("12/12 a cara trazida sai de `referencias/` com `..`: FALTA o mínimo", com_a_cara_do_dono("Cara trazida pelo dono: referencias/../src/telas/"))
    sem_a_excecao("12/12 a cara trazida é `referencias/` inteira (o instalador sempre põe um arquivo nela): FALTA o mínimo",
                  com_a_cara_do_dono("Cara trazida pelo dono: referencias/", arquivos=(("referencias/COMO-USAR.md", "como usar"),)))
    sem_a_excecao("12/12 confirmada só com espaços entre as aspas: FALTA o mínimo",
                  com_a_cara_do_dono("Cara trazida pelo dono: referencias/marca/", 'Confirmada pelo dono: "     "', arquivos=(("referencias/marca/logo.png", "png"),)))
    def nenhuma_montada(r: Path) -> None:
        for pasta_da_direcao in (r / ".delta-11/luz/amostras").iterdir():
            if pasta_da_direcao.is_dir() and pasta_da_direcao.name != "node_modules":
                shutil.rmtree(pasta_da_direcao)
        com_a_cara_do_dono("Cara trazida pelo dono: referencias/marca/", so_a_clara=False, arquivos=(("referencias/marca/logo.png", "png"),))(r)
    sem_a_excecao("12/12 as duas linhas certas mas NENHUMA direção montada: FALTA (a cara só vale montada)", nenhuma_montada,
                  esperado="FALTA: 0 direção(ões) na amostra; o dono escolhe entre pelo menos 3")
    # 13/12 — as fontes e a logomarca, pelo que a tela carrega: a direção que cita uma fonte sem carregá-la (tirou o link "para abrir sem
    # internet") falta; no produto que já existe, a direção que larga as fontes ou a logomarca da tela original falta.
    def direcao_com_estilo(css: str, cabeca: str = "", nome: str = "clara", arquivos: tuple = ()):
        def mudar(r: Path) -> None:
            pasta = f".delta-11/luz/amostras/{nome}"
            shutil.rmtree(r / pasta, ignore_errors=True)
            escrever(r, f"{pasta}/inicio.html", f'<head>{cabeca}{LINK_DO_SORTEIO}<link rel="stylesheet" href="estilo/tela.css"></head><h1>Encomendas</h1>'
                                                 '<a href="encomenda.html">Nova</a>\n')
            escrever(r, f"{pasta}/encomenda.html", '<link rel="stylesheet" href="estilo/tela.css"><h1>Bolo</h1><a href="inicio.html">Voltar</a>\n')
            escrever(r, f"{pasta}/estilo/tela.css", css)
            for relativo, texto in arquivos:
                escrever(r, f"{pasta}/{relativo}", texto)
        return mudar
    LINK_DAS_FONTES = '<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;600&family=Bebas+Neue&display=swap" rel="stylesheet">'
    CSS_COM_FONTES = ":root { --font-texto: 'Inter Tight', system-ui, sans-serif; --font-size-base: 16px; }\nh1 { font-family: \"Bebas Neue\", sans-serif !important; }\n"
    caso("13/12 direção que cita fontes sem carregá-las (o link das fontes tirado): FALTA, com o nome de cada fonte",
         direcao_com_estilo(CSS_COM_FONTES), "camada-1",
         "FALTA: a direção clara pede fontes que não carrega (o navegador põe outra no lugar e a cara quebra): Bebas Neue, Inter Tight.")
    caso("13/12 as mesmas fontes, com o link do serviço de fontes na página: OK, sem FALTA (o tamanho na variável `--font-size` não conta como fonte)",
         direcao_com_estilo(CSS_COM_FONTES, LINK_DAS_FONTES), "camada-1", "OK: 3 direção(ões) prontas", True)
    caso("13/12 a fonte num `@font-face` com o arquivo dela na pasta (abre sem internet): OK, sem FALTA",
         direcao_com_estilo("@font-face { font-family: 'Marca'; src: url('../fontes/marca.woff2') format('woff2'); }\nbody { font-family: Marca, serif; }\n",
                            arquivos=(("fontes/marca.woff2", "fonte"),)), "camada-1", "OK: 3 direção(ões) prontas", True)
    caso("13/12 o `@font-face` aponta um arquivo que não existe: FALTA",
         direcao_com_estilo("@font-face { font-family: 'Marca'; src: url('../fontes/marca.woff2'); }\nbody { font-family: Marca, serif; }\n"),
         "camada-1", "FALTA: a direção clara pede fontes que não carrega (o navegador põe outra no lugar e a cara quebra): Marca.")
    caso("13/12 só fontes do sistema (`system-ui`, `Arial`, `inherit`): nada a carregar, sem FALTA",
         direcao_com_estilo("body { font-family: system-ui, Arial, sans-serif; } p { font-family: inherit; }\n"), "camada-1", "OK: 3 direção(ões) prontas", True)
    def produto_que_ja_existe(r: Path) -> None:
        """A tela original: a página da raiz carrega as fontes pelo link, o estilo e a logomarca."""
        escrever(r, "index.html", f'<head>{LINK_DAS_FONTES}<link rel="stylesheet" href="estilo/tela.css"></head><img src="imagens/logo.svg"><h1>Encomendas</h1>\n')
        escrever(r, "estilo/tela.css", CSS_COM_FONTES)
        escrever(r, "imagens/logo.svg", "<svg/>")
    def ja_existe_e(*mudancas):
        return lambda r: [produto_que_ja_existe(r)] + [m(r) for m in mudancas]
    caso("13/12 produto que já existe, direção que guarda as fontes e a logomarca da tela original: OK, sem FALTA",
         ja_existe_e(*(direcao_com_estilo(CSS_COM_FONTES, LINK_DAS_FONTES + '<img src="imagens/logo.svg">', nome=n, arquivos=(("imagens/logo.svg", "<svg/>"),))
                       for n in ("clara", "escura", "colorida"))), "camada-1", "OK: 3 direção(ões) prontas", True)
    caso("13/12 produto que já existe, direção que trocou as fontes por outras, carregadas: FALTA, largou as fontes do produto",
         ja_existe_e(direcao_com_estilo("body { font-family: 'Roboto', sans-serif; }\n",
                                        '<link href="https://fonts.googleapis.com/css2?family=Roboto" rel="stylesheet"><img src="imagens/logo.svg">',
                                        arquivos=(("imagens/logo.svg", "<svg/>"),))),
         "camada-1", "FALTA: a direção clara largou fontes do produto que já existe: Bebas Neue, Inter Tight (a cara do produto é intocável")
    caso("13/12 produto que já existe, direção que trocou a logomarca por texto: FALTA",
         ja_existe_e(direcao_com_estilo(CSS_COM_FONTES, LINK_DAS_FONTES)), "camada-1",
         "FALTA: a direção clara não mostra a logomarca do produto (logo.svg): a tela dela não a carrega.")
    # A issue #8: as páginas numa subpasta. O produto que já existe guarda a tela em `site/` (com endereços que começam por `/`, a raiz do
    # site), e as direções guardam as páginas soltas em `src/`. Antes, a lista das entradas vinha vazia: fontes e logomarca sem conferência.
    def produto_em_subpasta(r: Path) -> None:
        escrever(r, "site/index.html", f'<head>{LINK_DAS_FONTES}<link rel="stylesheet" href="/estilo/tela.css"></head><img src="/imagens/logo.svg"><h1>Encomendas</h1>\n')
        escrever(r, "site/estilo/tela.css", CSS_COM_FONTES)
        escrever(r, "site/imagens/logo.svg", "<svg/>")
    def direcao_em_src(css: str, cabeca: str, nome: str):
        def mudar(r: Path) -> None:
            pasta = f".delta-11/luz/amostras/{nome}"
            shutil.rmtree(r / pasta, ignore_errors=True)
            escrever(r, f"{pasta}/src/inicio.html", f'<head>{cabeca}{LINK_DO_SORTEIO}<link rel="stylesheet" href="estilo/tela.css"></head><h1>Encomendas</h1>'
                                                     '<a href="encomenda.html">Nova</a>\n')
            escrever(r, f"{pasta}/src/encomenda.html", '<link rel="stylesheet" href="estilo/tela.css"><h1>Bolo</h1><a href="inicio.html">Voltar</a>\n')
            escrever(r, f"{pasta}/src/estilo/tela.css", css)
            escrever(r, f"{pasta}/src/imagens/logo.svg", "<svg/>")
        return mudar
    guarda_a_cara = LINK_DAS_FONTES + '<img src="imagens/logo.svg">'
    caso("a issue #8: produto com as páginas em site/ e direções com as páginas em src/, guardando fontes e logomarca: OK, sem FALTA",
         lambda r: [produto_em_subpasta(r)] + [direcao_em_src(CSS_COM_FONTES, guarda_a_cara, n)(r) for n in ("clara", "escura", "colorida")],
         "camada-1", "OK: 3 direção(ões) prontas", True)
    caso("a issue #8: o mesmo, com a direção clara trocando as fontes: FALTA (antes passava sem conferência)",
         lambda r: [produto_em_subpasta(r)] + [direcao_em_src(CSS_COM_FONTES if n != "clara" else "body { font-family: 'Roboto', sans-serif; }\n",
                    guarda_a_cara if n != "clara" else '<link href="https://fonts.googleapis.com/css2?family=Roboto" rel="stylesheet"><img src="imagens/logo.svg">', n)(r)
                    for n in ("clara", "escura", "colorida")],
         "camada-1", "FALTA: a direção clara largou fontes do produto que já existe: Bebas Neue, Inter Tight")
    caso("13/12 Camada 2 em diante: o produto cuja tela pede uma fonte que não carrega: FALTA",
         lambda r: (escrever(r, "index.html", '<link rel="stylesheet" href="src/tela.css"><div id="raiz"></div>\n'),
                    escrever(r, "src/tela.css", "body { font-family: 'Fraunces', serif; }\n")), "camada-2",
         "FALTA: o produto pede fontes que não carrega (o navegador põe outra no lugar e a cara quebra): Fraunces.")
    # 13/12 — a criatividade do PIXEL: o sorteio de cada direção, as fotos e a nota da avaliação de outra conversa.
    escura = ".delta-11/luz/amostras/escura"
    def sem_a_linha(r: Path) -> None:
        escrever(r, ".delta-11/luz/amostras/sorteio.md", SORTEIO.replace("- escura:", "- outra:"))
    def notas_da_escura(*linhas: str):
        return lambda r: escrever(r, ".delta-11/luz/amostras/rodadas.md", RODADAS.replace(
            "- escura: design 8, originalidade 8, acabamento 8, funcionamento 9 — a hierarquia segura a tela\n", "".join(l + "\n" for l in linhas)))
    def codigo_depois_das_fotos(r: Path) -> None:
        tela = r / escura / "src/telas/Telas.tsx"
        depois = (r / escura / "test-results/capturas/inicio-celular.png").stat().st_mtime + 60
        os.utime(tela, (depois, depois))
    caso("13/12 direção sem a linha dela no sorteio: FALTA", sem_a_linha, "camada-1", "FALTA: a direção escura sem a linha dela em `.delta-11/luz/amostras/sorteio.md`")
    caso("13/12 direção que não carrega as fontes que o sorteio deu: FALTA, com o nome de cada uma",
         lambda r: escrever(r, f"{escura}/index.html", '<div id="raiz"></div>\n'), "camada-1",
         "FALTA: a direção escura não carrega as fontes que o sorteio deu a ela: Fraunces, Manrope.")
    caso(f"13/12 direção sem uma das fotos: {foto}", lambda r: (r / escura / "test-results/capturas/inicio-celular.png").unlink(), "camada-1",
         f"{foto}: a direção escura sem as fotos inicio-celular.png")
    caso(f"13/12 fotos de antes da última mudança no código da direção: {foto}", codigo_depois_das_fotos, "camada-1",
         f"{foto}: as fotos da direção escura são de antes da última mudança no código dela")
    caso(f"13/12 direção sem nota na seção `## Notas`: {foto}", notas_da_escura(), "camada-1", f"{foto}: a direção escura sem nota na seção `## Notas`")
    caso("13/12 nota abaixo de `nota_min` com avaliações por fazer: FALTA, volta ao PIXEL",
         notas_da_escura("- escura: design 5, originalidade 8, acabamento 7, funcionamento 8 — cara de modelo pronto"), "camada-1",
         "FALTA: a direção escura tirou design 5 e originalidade 8, abaixo de 7 (`nota_min`)")
    caso("13/12 nota baixa na terceira avaliação (`avaliacoes_max`): só INFORMA, o dono decide vendo",
         notas_da_escura(*["- escura: design 6, originalidade 5, acabamento 7, funcionamento 8 — ainda genérica"] * 3), "camada-1",
         "INFORMA: a direção escura ficou com design 6 e originalidade 5 depois de 3 avaliações", True)
    caso("13/12 nota baixa e depois, refeita, acima do mínimo: vale a última, sem FALTA",
         notas_da_escura("- escura: design 5, originalidade 5, acabamento 7, funcionamento 8 — genérica",
                         "- escura: design 8, originalidade 9, acabamento 8, funcionamento 8 — agora tem opinião"), "camada-1",
         "OK: 3 direção(ões) prontas para o dono abrir", True)
    def cara_trazida_sem_sorteio(r: Path) -> None:
        (r / ".delta-11/luz/amostras/sorteio.md").unlink()
        escrever(r, ".delta-11/luz/amostras/rodadas.md", RODADAS.split("## Notas")[0])
        com_a_cara_do_dono("Cara trazida pelo dono: referencias/marca/", arquivos=(("referencias/marca/logo.png", "png"),))(r)
    caso("13/12 a cara trazida pelo dono não se sorteia nem se avalia: sem sorteio e sem notas, sem FALTA", cara_trazida_sem_sorteio, "camada-1",
         "INFORMA: uma direção basta", True)
    conferencia = carregar_a_conferencia()
    def devendo(nome: str, mudar, esperado) -> None:
        raiz = produto_com_tela(base, f"devendo-{len(resultados):02d}")
        for numero in (1, 2, 3):
            escrever(raiz, f".delta-11/quadro/camada-{numero}/quadro.md", "# Quadro\n\nSituação: " + ("aberto" if numero == 3 else "selado") + "\n")
        mudar(raiz)
        achado = conferencia.camadas_que_devem(raiz)
        resultados.append((nome, esperado(achado), repr(achado)))
    devendo("as camadas que já passaram, certas: nada deve", lambda r: None, lambda a: a == [])
    devendo("a Camada 1 que passou sem protótipos deve (o projeto atualizado de uma versão anterior)",
            lambda r: [shutil.rmtree(d) for d in (r / ".delta-11/luz/amostras").iterdir() if d.is_dir() and d.name != "node_modules"],
            lambda a: len(a) == 1 and a[0][0] == 1 and any("protótipos" in f for f in a[0][1])
            and "luz-do-produto.md" in conferencia.dizer_o_que_devem(a))
    devendo("a Camada 2 pulada deve (nunca foi feita nesta versão)", lambda r: shutil.rmtree(r / ".delta-11/quadro/camada-2"),
            lambda a: [n for n, _ in a] == [2] and "nunca foi feita" in a[0][1][0])
    devendo("reaberta e certa de novo, a Camada 1 não deve: vale a última reabertura",
            lambda r: escrever(r, ".delta-11/quadro/camada-1-r1/quadro.md", "# Quadro\n\nSituação: selado\n"), lambda a: a == [])
    def com_select_cru(r: Path) -> None:
        escrever(r, "src/telas/Filtro.tsx", "export const Filtro = () => (\n  <form>\n    <select name=\"x\"><option>a</option></select>\n  </form>\n);\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "front: src/telas/Filtro.tsx\n\nEsteira: entrou")
    devendo("15/12 a Camada 3 aberta com uma caixa de seleção crua: a Camada 2 deve, com o arquivo e a linha, e a regra aponta o design",
            com_select_cru, lambda a: [n for n, _ in a] == [2] and any("src/telas/Filtro.tsx:3" in f for f in a[0][1])
            and "design-de-interface.md" in conferencia.dizer_o_que_devem(a))
    return resultados

def manifesto(funcionalidade: str, telas: list | None = None, **campos) -> str:
    """O manifesto de uma funcionalidade, certo; os campos dados trocam os de saída (`None` num campo o tira)."""
    dados = {"nome": funcionalidade, "implementacao": "real", "chave": None, "ligacoes": [], "tarefas": [], "assuntos_de_seguranca": [],
             "telas": [{"nome": funcionalidade, "endereco": f"/{funcionalidade}", "tem_de_aparecer": ["Um texto"]}] if telas is None else telas}
    dados.update(campos)
    return json.dumps({campo: valor for campo, valor in dados.items() if valor is not ...}, ensure_ascii=False)


def casos_das_funcionalidades(base: Path) -> list[tuple[str, bool, str]]:
    """O pulso da conferência dos manifestos das funcionalidades (24/12): o produto sem manifesto não leva falta; o manifesto torto, a
    tela em dois manifestos, o tests/telas.json diferente e a funcionalidade simulada sem a prova dão FALTA; o certo sai OK."""
    resultados = []
    onde = "src/features"
    def caso(nome: str, montar, esperado: str | None, sem_a_falta: bool = False, nao_pode: str | None = None) -> None:
        raiz = base / f"funcionalidades-{len(resultados):02d}"
        raiz.mkdir()
        montar(raiz)
        saida = "\n".join(conferencia.conferir_as_funcionalidades(raiz))
        certo = (saida == "" if esperado is None else esperado in saida) and (sem_falta(saida) if sem_a_falta else True)
        if nao_pode is not None:
            certo = certo and nao_pode not in saida
        resultados.append((nome, certo, saida or "(nenhuma linha)"))

    def duas_certas(raiz: Path) -> None:
        escrever(raiz, f"{onde}/pedidos/manifesto-da-funcionalidade.json", manifesto(
            "pedidos", ligacoes=[{"origem": "pedidos", "texto": "Ver clientes", "destino": "clientes"}],
            tarefas=[{"tarefa": "Ver os clientes", "de": "pedidos", "ate": "clientes"}]))
        escrever(raiz, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes"))
        # o mesmo conteúdo em outra ordem e sem os campos vazios: a comparação é pelo sentido
        escrever(raiz, "tests/telas.json", json.dumps({
            "tarefas": [{"ate": "clientes", "de": "pedidos", "tarefa": "Ver os clientes"}],
            "ligacoes": [{"destino": "clientes", "texto": "Ver clientes", "origem": "pedidos"}],
            "telas": [{"tem_de_aparecer": ["Um texto"], "endereco": "/pedidos", "nome": "pedidos", "estados": []},
                      {"nome": "clientes", "endereco": "/clientes", "tem_de_aparecer": ["Um texto"]}]}, ensure_ascii=False))

    def com(mudar):
        def montar(raiz: Path) -> None:
            duas_certas(raiz)
            mudar(raiz)
        return montar

    caso("produto sem manifesto nenhum (o que selou a Camada 2 antes da regra): nenhuma linha, nenhuma falta",
         lambda r: escrever(r, "src/telas/Telas.tsx", TELAS_NO_CODIGO), None)
    caso("duas funcionalidades certas e o tests/telas.json igual pelo sentido (outra ordem, sem os campos vazios): OK, sem FALTA", duas_certas,
         "OK: tests/telas.json igual aos manifestos das funcionalidades.", True)
    caso("as duas certas: a linha que conta os manifestos completos", duas_certas, "OK: 2 funcionalidade(s) com o manifesto completo.", True)
    caso("manifesto que não é JSON: FALTA", com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", "{nome: clientes")),
         "FALTA: src/features/clientes/manifesto-da-funcionalidade.json ilegível")
    caso("manifesto que é uma lista, não um objeto: FALTA", com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", "[]")),
         "FALTA: src/features/clientes/manifesto-da-funcionalidade.json ilegível")
    caso("manifesto sem dizer se é simulada ou real: FALTA",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", implementacao="pronta"))),
         'FALTA: src/features/clientes/manifesto-da-funcionalidade.json: "implementacao" tem de ser "simulada" ou "real".')
    caso("manifesto sem nome: FALTA", com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", nome=" "))),
         'manifesto-da-funcionalidade.json: sem "nome"')
    caso("manifesto sem o campo da chave: FALTA", com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", chave=...))),
         'sem "chave" (é `null` na funcionalidade que não tem chave)')
    caso("chave sem o responsável: FALTA",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", chave={"nome": "clientes", "retirar_ate": "2999-01-01"}))),
         'a "chave" tem de ter "nome", "responsavel" e "retirar_ate"')
    caso("chave com a data de retirada que não é data: FALTA",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json",
                                manifesto("clientes", chave={"nome": "clientes", "responsavel": "o dono", "retirar_ate": "2026-02-31"}))),
         '"retirar_ate" tem de ser uma data no formato AAAA-MM-DD')
    caso("tela sem endereço: FALTA",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", telas=[{"nome": "clientes"}]))),
         '"telas" tem de ser uma lista (vazia no que não tem tela), cada tela com "nome" e "endereco"')
    # O campo `assuntos_de_seguranca`, lista (pode ser vazia) só com os seis valores
    caso("manifesto sem o campo assuntos_de_seguranca: falta dita como regra nova",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", assuntos_de_seguranca=...))),
         'FALTA: src/features/clientes/manifesto-da-funcionalidade.json: sem "assuntos_de_seguranca"')
    caso("assuntos_de_seguranca com um valor fora da lista: FALTA que lista os seis valores",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", assuntos_de_seguranca=["pagamento"]))),
         '"assuntos_de_seguranca" tem de ser uma lista (vazia quando não toca nenhum) só com: login-ou-permissao, dado-pessoal, '
         'dinheiro, envio-de-arquivo, chave-ou-segredo, dado-de-fora')
    caso("assuntos_de_seguranca vazio: sem FALTA",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", assuntos_de_seguranca=[]))),
         "OK: 2 funcionalidade(s) com o manifesto completo.", True)
    caso("assuntos_de_seguranca com dinheiro: sem FALTA",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", assuntos_de_seguranca=["dinheiro"]))),
         "OK: 2 funcionalidade(s) com o manifesto completo.", True)
    caso("a mesma tela em dois manifestos: FALTA, com os dois endereços",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json",
                                manifesto("clientes", telas=[{"nome": "pedidos", "endereco": "/outra"}]))),
         'FALTA: a tela "pedidos" está em dois manifestos: src/features/clientes/manifesto-da-funcionalidade.json e src/features/pedidos/manifesto-da-funcionalidade.json.')
    caso("o mesmo nome de funcionalidade em dois manifestos: FALTA",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", nome="pedidos"))),
         'FALTA: a funcionalidade "pedidos" está em dois manifestos')
    caso("tests/telas.json com uma tela a menos que os manifestos: FALTA",
         com(lambda r: escrever(r, "tests/telas.json", json.dumps({"telas": [{"nome": "pedidos", "endereco": "/pedidos", "tem_de_aparecer": ["Um texto"]}],
                                                                       "ligacoes": [], "tarefas": []}))),
         "FALTA: tests/telas.json diferente dos manifestos das funcionalidades")
    caso("tests/telas.json com o texto que tem de aparecer diferente do manifesto: FALTA",
         com(lambda r: escrever(r, "tests/telas.json", (r / "tests/telas.json").read_text(encoding="utf-8").replace("Um texto", "Outro texto", 1))),
         "FALTA: tests/telas.json diferente dos manifestos das funcionalidades")
    caso("os manifestos declaram telas e não há tests/telas.json: FALTA", com(lambda r: (r / "tests/telas.json").unlink()),
         "FALTA: os manifestos declaram 2 tela(s) e não há tests/telas.json legível")
    caso("software sem tela (manifestos com a lista de telas vazia): não pede tests/telas.json, sem FALTA",
         lambda r: escrever(r, "servico/cobranca/manifesto-da-funcionalidade.json", manifesto("cobranca", telas=[])),
         "OK: 1 funcionalidade(s) com o manifesto completo.", True, "telas.json")
    caso("manifesto em qualquer pasta do produto (não só na da base pronta) é achado pelo nome do arquivo",
         lambda r: escrever(r, "app/modulos/cobranca/manifesto-da-funcionalidade.json", manifesto("cobranca", implementacao="pronta")),
         "FALTA: app/modulos/cobranca/manifesto-da-funcionalidade.json")
    caso("manifesto dentro das bibliotecas, do que é gerado e das pastas escondidas não conta",
         lambda r: [escrever(r, f"{pasta}/x/manifesto-da-funcionalidade.json", "torto") for pasta in ("node_modules", "dist", ".delta-11/luz/amostras/clara/src/features", ".git")],
         None)

    simulada = lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json", manifesto("clientes", implementacao="simulada"))
    caso("funcionalidade simulada sem a prova nos testes: FALTA, e a lista das simuladas", com(simulada),
         "FALTA: há funcionalidade simulada e nenhum teste do produto traz a marca `simuladas-fora-da-versao-publicada`")
    caso("a lista das simuladas vem como informação", com(simulada), "INFORMA: funcionalidade(s) ainda simulada(s), fora da versão publicada: clientes.")
    caso("a marca num arquivo que não é teste não vale como prova: FALTA",
         com(lambda r: [simulada(r), escrever(r, "src/app/App.tsx", "// simuladas-fora-da-versao-publicada\n")]),
         "FALTA: há funcionalidade simulada e nenhum teste do produto traz a marca")
    caso("funcionalidade simulada com a prova na pasta dos testes: sem FALTA",
         com(lambda r: [simulada(r), escrever(r, "tests/funcionalidades.test.tsx", "// A prova: simuladas-fora-da-versao-publicada\n")]),
         "INFORMA: funcionalidade(s) ainda simulada(s), fora da versão publicada: clientes.", True)
    caso("a prova num teste que mora na pasta da funcionalidade também vale: sem FALTA",
         com(lambda r: [simulada(r), escrever(r, f"{onde}/clientes/visibilidade.test.ts", "// simuladas-fora-da-versao-publicada\n")]),
         "OK: 2 funcionalidade(s) com o manifesto completo.", True)
    caso("a prova só dentro das bibliotecas não vale: FALTA",
         com(lambda r: [simulada(r), escrever(r, "node_modules/x/tests/a.test.ts", "// simuladas-fora-da-versao-publicada\n")]),
         "FALTA: há funcionalidade simulada e nenhum teste do produto traz a marca")
    caso("chave com a data de retirada vencida: só informa, com o nome, a data e o responsável, sem FALTA",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json",
                                manifesto("clientes", chave={"nome": "clientes-novos", "responsavel": "o dono", "retirar_ate": "2020-01-01"}))),
         "INFORMA: chave(s) de funcionalidade com a data de retirada vencida: clientes-novos (2020-01-01, o dono).", True)
    caso("chave com a data de retirada no futuro: nada sobre vencimento, sem FALTA",
         com(lambda r: escrever(r, f"{onde}/clientes/manifesto-da-funcionalidade.json",
                                manifesto("clientes", chave={"nome": "clientes-novos", "responsavel": "o dono", "retirar_ate": "2999-01-01"}))),
         "OK: 2 funcionalidade(s) com o manifesto completo.", True, "vencida")

    def atalho(raiz: Path) -> None:
        duas_certas(raiz)
        escrever(raiz, "fora.json", manifesto("clientes"))
        alvo = raiz / onde / "clientes" / "manifesto-da-funcionalidade.json"
        alvo.unlink()
        alvo.symlink_to(raiz / "fora.json")
    try:
        caso("manifesto que é um atalho para outro arquivo não é lido: FALTA", atalho, "manifesto-da-funcionalidade.json ilegível")
    except OSError:  # o Windows sem permissão de criar atalho: o caso não se aplica
        pass

    # Pela conferência inteira: o produto e cada direção da Camada 1 que é cópia da base
    raiz = produto_com_tela(base, "funcionalidades-no-produto")
    escrever(raiz, "src/features/encomendas/manifesto-da-funcionalidade.json", manifesto("encomendas", implementacao="pronta"))
    saida = "\n".join(conferencia.conferir(raiz, "camada-3"))
    resultados.append(("a conferência da camada vê o manifesto torto do produto: FALTA",
                       'FALTA: src/features/encomendas/manifesto-da-funcionalidade.json: "implementacao" tem de ser' in saida, saida))
    raiz = produto_com_tela(base, "funcionalidades-sem-manifesto")
    saida = "\n".join(conferencia.conferir(raiz, "camada-3"))
    resultados.append(("a conferência da camada não fala de manifesto no produto que não tem nenhum", "manifesto" not in saida, saida))
    raiz = produto_com_tela(base, "funcionalidades-na-direcao")
    escrever(raiz, ".delta-11/luz/amostras/clara/src/features/encomendas/manifesto-da-funcionalidade.json", manifesto("encomendas"))
    saida = experiencia(raiz, "camada-1")
    resultados.append(("a direção da Camada 1 com manifesto e sem o tests/telas.json gerado: FALTA, com o nome da direção",
                       "FALTA: na direção clara, os manifestos declaram 1 tela(s) e não há tests/telas.json legível" in saida, saida))
    escrever(raiz, ".delta-11/luz/amostras/clara/tests/telas.json",
             json.dumps({"telas": [{"nome": "encomendas", "endereco": "/encomendas", "tem_de_aparecer": ["Um texto"]}], "ligacoes": [], "tarefas": []}))
    saida = experiencia(raiz, "camada-1")
    resultados.append(("a direção da Camada 1 com o manifesto e o tests/telas.json iguais: OK, sem FALTA",
                       "OK: na direção clara, tests/telas.json igual aos manifestos das funcionalidades." in saida and sem_falta(saida), saida))
    return resultados


def colecao_de_telas(raiz: Path, nome: str, quando: float | None = None) -> None:
    """Uma coleção de telas da mesa de desenho (Camada 3 em diante): um `inicio.html` que só liga estados de tela soltos."""
    pasta = f".delta-11/luz/amostras/{nome}"
    escrever(raiz, f"{pasta}/inicio.html", '<h1>Estados</h1><a href="vazio.html">Vazio</a><a href="cheio.html">Cheio</a>\n')
    escrever(raiz, f"{pasta}/vazio.html", "<p>Nada ainda</p>\n")
    escrever(raiz, f"{pasta}/cheio.html", "<p>Três encomendas</p>\n")
    if quando:
        for arquivo in (raiz / pasta).iterdir():
            os.utime(arquivo, (quando, quando))


def so_as_fotos(raiz: Path, nome: str) -> None:
    """A direção que ficou só com as fotos: sem o projeto, sem as telas e sem páginas."""
    pasta = raiz / f".delta-11/luz/amostras/{nome}"
    for parte in ("package.json", "index.html"):
        (pasta / parte).unlink()
    shutil.rmtree(pasta / "src")


def casos_das_colecoes_antigas(base: Path) -> list[tuple[str, bool, str]]:
    """Issue #5 (16/12): depois que a Camada 1 passou, as coleções de telas da mesa de desenho não são direções (não pedem sorteio nem
    nota e não enchem o mínimo); a escolhida continua tendo de provar a tela; na primeira vez da Camada 1 e na reaberta, a pasta nova é direção."""
    resultados = []
    def caso(nome: str, mudar, quadro: str, presentes: tuple, ausentes: tuple = ()) -> None:
        raiz = produto_com_tela(base, f"colecao-{len(resultados):02d}")
        mudar(raiz)
        saida = experiencia(raiz, quadro)
        resultados.append((nome, all(t in saida for t in presentes) and not any(t in saida for t in ausentes), saida))
    colecoes = ("estados-agenda", "estados-painel", "estados-pedido")
    def a_issue(r: Path) -> None:
        for nome in colecoes:
            colecao_de_telas(r, nome)
        so_as_fotos(r, "clara")
    caso("issue #5: três coleções antigas e a escolhida só com fotos: as coleções são história e a escolhida deve o protótipo", a_issue, "camada-1",
         ("INFORMA: em `.delta-11/luz/amostras/`, estados-agenda, estados-painel, estados-pedido: sem linha no sorteio",
          "FALTA: a direção clara, a escolhida pela Luz, sem o protótipo"),
         ("estados-agenda sem a linha dela", "estados-painel sem nota", "OK: 3 direção", "OK: 6 direção", "direção(ões) na amostra"))
    def so_colecoes(r: Path) -> None:
        for nome in ("escura", "colorida"):
            shutil.rmtree(r / f".delta-11/luz/amostras/{nome}")
        for nome in colecoes:
            colecao_de_telas(r, nome)
    caso("issue #5: as coleções antigas não enchem o mínimo de direções", so_colecoes, "camada-1",
         ("FALTA: 1 direção(ões) na amostra; o dono escolhe entre pelo menos 3",), ("OK: 4 direção",))
    caso("a coleção com linha no sorteio (`feita antes do sorteio`) volta a ser direção e conta", lambda r: (colecao_de_telas(r, "antiga"),
         escrever(r, ".delta-11/luz/amostras/sorteio.md", SORTEIO + "- antiga: feita antes do sorteio\n")), "camada-1",
         ("a direção antiga sem nota",), ("sem linha no sorteio nem nota",))
    def primeira_vez(r: Path) -> None:
        for nome in ("camada-2", "camada-3"):
            shutil.rmtree(r / f".delta-11/quadro/{nome}")
        colecao_de_telas(r, "nova")
    caso("na primeira vez da Camada 1, toda pasta com tela é direção: a nova sem sorteio deve a linha dela", primeira_vez, "camada-1",
         ("a direção nova sem a linha dela em `.delta-11/luz/amostras/sorteio.md`",), ("sem linha no sorteio nem nota",))
    def reaberta(r: Path) -> None:
        escrever(r, ".delta-11/quadro/camada-1/selo.md", "# Selo\n\nSELADO\n")
        abertura = r / ".delta-11/quadro/camada-1-r2/abertura.md"
        escrever(r, abertura.relative_to(r).as_posix(), "# Abertura\n")
        os.utime(abertura, (abertura.stat().st_mtime - 3600,) * 2)
        colecao_de_telas(r, "estados-agenda", abertura.stat().st_mtime - 3600)
        colecao_de_telas(r, "mistura")
    caso("na Camada 1 reaberta, a pasta feita depois que ela abriu é direção (deve o sorteio); a coleção de antes é história", reaberta, "camada-1-r2",
         ("a direção mistura sem a linha dela em `.delta-11/luz/amostras/sorteio.md`", "INFORMA: em `.delta-11/luz/amostras/`, estados-agenda: sem linha"),
         ("estados-agenda sem a linha dela",))
    return resultados


def casos_das_pecas_do_visual(base: Path) -> list[tuple[str, bool, str]]:
    """15/12 todo o visual pelas bibliotecas: a peça crua do navegador no código do produto dá FALTA com o arquivo e a linha; a peça da
    base, o campo de arquivo escondido e o comentário que explica a regra dão OK; o CSS sem a barra de rolagem do produto dá FALTA; o
    produto de terminal não confere nada; e a conferência da Camada 2 em diante a inclui."""
    resultados = []
    def caso(nome: str, arquivos: dict, esperado: str, certo_sem_falta: bool = False, luz: str = "", tirar_o_tema: bool = False) -> None:
        raiz = produto_com_tela(base, f"pecas-{len(resultados):02d}")
        if luz:
            escrever(raiz, ".delta-11/luz.md", luz)
        if tirar_o_tema:
            (raiz / "src/aparencia/tema.css").unlink()
        for rel, texto in arquivos.items():
            escrever(raiz, rel, texto)
        git(raiz, "add", "-A")
        git(raiz, "commit", "-q", "--allow-empty", "-m", "front: telas\n\nEsteira: entrou")
        saida = "\n".join(conferencia.conferir_as_pecas_do_visual(raiz))
        certo = (esperado in saida) if esperado else saida == ""
        resultados.append((nome, certo and (sem_falta(saida) if certo_sem_falta else True), saida))

    caso("o produto com tela certo: nenhuma peça crua e a barra de rolagem com o estilo do produto, sem FALTA", {},
         "OK: nenhuma peça crua do navegador no produto", True)
    caso("uma caixa de seleção crua: FALTA com o arquivo, a linha e a peça que a substitui",
         {"src/telas/Filtro.tsx": "export const Filtro = () => (\n  <form>\n    <select name=\"x\"><option>a</option></select>\n  </form>\n);\n"},
         "src/telas/Filtro.tsx:3 (`<select`): use `Selecao` de src/components/")
    caso("caixa de marcar crua em várias linhas, com uma seta no meio da marca: FALTA",
         {"src/telas/Lista.tsx": "export const L = ({ m }) => (\n  <input\n    onChange={(e) => m(e)}\n    type=\"checkbox\"\n  />\n);\n"},
         "src/telas/Lista.tsx:2 (`<input type=\"checkbox\"`): use `CaixaDeMarcar`")
    caso("data, escolha e janela do navegador cruas: FALTA para cada uma",
         {"src/telas/Agenda.tsx": "export function Agenda() {\n  if (confirm(\"apagar?\")) return <input type='date' />;\n  return <input type={\"radio\"} />;\n}\n"},
         "src/telas/Agenda.tsx:2 (`confirm(`)")
    caso("o campo de arquivo escondido que a peça Arquivo aciona é o único cru permitido: OK",
         {"src/components/Arquivo.tsx": "export const A = () => <input type=\"file\" className=\"sr-only\" />;\n"},
         "OK: nenhuma peça crua do navegador no produto", True)
    caso("a peça da biblioteca com maiúscula (`<Dialog.Root>`, `<Select.Trigger>`) não é a crua do navegador: OK",
         {"src/components/Janela.tsx": "export const J = () => (\n  <Dialog.Root>\n    <Select.Trigger />\n  </Dialog.Root>\n);\n"},
         "OK: nenhuma peça crua do navegador no produto", True)
    caso("o campo de arquivo à mostra: FALTA", {"src/telas/Envio.tsx": "export const E = () => <input type=\"file\" />;\n"},
         "src/telas/Envio.tsx:1 (`<input type=\"file\"`): use `Arquivo`")
    caso("o comentário que explica a regra, os testes e o que é de fora do produto não contam: OK",
         {"src/components/Selecao.tsx": "// Nunca o <select> do navegador.\nexport const S = () => null; // <dialog> nunca\n",
          "tests/filtro.spec.ts": "await page.locator('<select').click();\n", "src/telas/Filtro.test.tsx": "render(<select />);\n",
          "referencias/antigo.html": "<select></select>\n"},
         "OK: nenhuma peça crua do navegador no produto", True)
    # 24/12: `alert(` escrito dentro de um texto (a entrada maliciosa que uma prova manda) não abre janela nenhuma; a chamada de verdade conta.
    caso("a janela do navegador escrita só dentro de um texto entre aspas não conta: OK",
         {"src/api/prova-entradas.ts": 'const ruins = [\n  "javascript:alert(1)",\n  ["script", "alert(1)"],\n  { url: \'javascript:confirm(1)\' },\n  `prompt(1)`,\n];\n'
                                       'for (const ruim of ["http://loja.exemplo", "javascript:alert(1)", "data:text/html,x"]) recusar(ruim);\n'
                                       'const escapado = "ela disse \\"alert(1)\\" e saiu";\n'},
         "OK: nenhuma peça crua do navegador no produto", True)
    for nome, arquivo, linha in (
            ("com um texto como argumento", "Avisar.tsx", 'export const a = () => alert("javascript:alert(1)");'),
            ("depois de um texto na mesma linha", "Depois.tsx", "export const a = (m: string) => { registrar('alert(1)'); alert(m); };"),
            ("entre dois textos", "Entre.tsx", "export const a = (x: boolean) => (x ? 'sim' : alert('nao'));"),
            ("depois de um apóstrofo no texto da tela", "Apostrofo.tsx", "export const A = () => <p title='a'>Don't <b onClick={() => alert('x')}>sair</b></p>;"),
            ("depois de uma expressão regular com aspas", "Expressao.ts", "export const a = (s: string) => /['\"]/.test(s) && alert('aspas');"),
            ("dentro de `${...}` num texto", "Modelo.ts", "export const a = () => `resposta: ${confirm('apagar?')}`;"),
            ("na marca de uma página", "Pagina.vue", '<template><b onclick="alert(1)">sair</b></template>')):
        caso(f"a janela do navegador chamada {nome}: FALTA", {f"src/telas/{arquivo}": linha + "\n"},
             f"src/telas/{arquivo}:1 (`{'confirm' if arquivo == 'Modelo.ts' else 'alert'}(`)")
    # A issue #17: a página histórica fora do aplicativo não conta; a servida conta, mesmo na mesma pasta; a lista vem inteira.
    radios = "<form>\n" + "".join(f'<input type="radio" name="r" value="{i}">\n' for i in range(4)) + "</form>\n"
    caso("a issue #17: a página de evidência arquivada em uploads/ não conta: OK",
         {"uploads/evidencia-2026-11.html": radios}, "OK: nenhuma peça crua do navegador no produto", True)
    def pagina_servida_e_copia(r_texto: str) -> dict:
        return {"index.html": '<a href="paginas/pedido.html">Pedido</a>\n', "paginas/pedido.html": r_texto, "paginas/pedido-copia-antiga.html": r_texto}
    caso("a issue #17: a página servida (o link da entrada chega nela) conta, e a cópia histórica na mesma pasta não: FALTA só da servida",
         pagina_servida_e_copia(radios), "paginas/pedido.html:2 (`<input type=\"radio\"`)")
    caso("a issue #17: a cópia histórica na mesma pasta não aparece na lista",
         pagina_servida_e_copia(radios), "(4, a lista inteira)")
    caso("a issue #17: a página que só a configuração cita (o vite.config de várias páginas) conta: FALTA",
         {"index.html": "<div id=\"raiz\"></div>\n", "vite.config.ts": "export default { build: { rollupOptions: { input: ['index.html', 'admin/painel.html'] } } };\n",
          "admin/painel.html": radios}, "admin/painel.html:2 (`<input type=\"radio\"`)")
    caso("a issue #17: com mais de 12 achados, a lista vem inteira (sem 'e mais')",
         {"src/telas/Muitas.tsx": "".join(f"export const C{i} = () => <select />;\n" for i in range(14))}, "src/telas/Muitas.tsx:14 (`<select`)")
    # A issue #18: a peça crua criada por função conta como a escrita; o campo escondido de verdade passa e o `aria-hidden` sozinho não.
    caso("a issue #18: `h('select')` (Vue/Preact): FALTA com o arquivo e a linha",
         {"src/telas/Filtro.ts": "import { h } from 'vue';\nexport const F = () => h('select', { name: 'x' });\n"}, "src/telas/Filtro.ts:2 (`h('select')`)")
    caso("a issue #18: `React.createElement(\"dialog\")`: FALTA",
         {"src/telas/Janela.js": "export const J = () =>\n  React.createElement(\"dialog\", { open: true });\n"}, "src/telas/Janela.js:2 (`React.createElement('dialog')`)")
    caso("a issue #18: `h('input', { type: 'checkbox' })`: FALTA",
         {"src/telas/Lista.ts": "export const L = () => h('input', {\n  onChange: (e) => m(e),\n  type: 'checkbox',\n});\n"},
         "src/telas/Lista.ts:1 (`input de type 'checkbox' criado por função`)")
    caso("a issue #18: `document.createElement('input')` com `campo.type = 'date'` depois: FALTA",
         {"src/telas/Agenda.js": "const campo = document.createElement('input');\ncampo.type = 'date';\n"}, "src/telas/Agenda.js:2 (`input de type 'date' criado por função`)")
    caso("a issue #18: `h('input', { type: 'text' })`, `h(Select)` da biblioteca e `evento.type = 'date'` sem campo criado: OK",
         {"src/telas/Busca.ts": "export const B = () => [h('input', { type: 'text' }), h(Select, {})];\n", "src/dados/evento.ts": "evento.type = 'date';\n"},
         "OK: nenhuma peça crua do navegador no produto", True)
    caso("a issue #18: o campo de arquivo com `display: none`, acionado pelo botão da peça: OK",
         {"src/components/Arquivo.tsx": "export const A = () => <input type=\"file\" style={{ display: \"none\" }} />;\n"},
         "OK: nenhuma peça crua do navegador no produto", True)
    caso("a issue #18: o campo de arquivo criado por função e escondido com `hidden: true`: OK",
         {"src/components/Arquivo.ts": "export const A = () => h('input', { type: 'file', hidden: true });\n"},
         "OK: nenhuma peça crua do navegador no produto", True)
    caso("a issue #18: o campo de arquivo só com `aria-hidden` está à mostra: FALTA",
         {"src/telas/Envio.tsx": "export const E = () => <input type=\"file\" aria-hidden=\"true\" />;\n"}, "src/telas/Envio.tsx:1 (`<input type=\"file\"`)")
    caso("a issue #18: o campo de arquivo com `hidden={false}` está à mostra: FALTA",
         {"src/telas/Envio2.tsx": "export const E = () => <input type=\"file\" hidden={false} />;\n"}, "src/telas/Envio2.tsx:1 (`<input type=\"file\"`)")
    caso("um endereço com // na mesma linha não esconde a peça crua: FALTA",
         {"src/telas/Link.tsx": "export const K = () => <a href=\"https://exemplo.com\"><select /></a>;\n"}, "src/telas/Link.tsx:1 (`<select`)")
    caso("nenhum CSS com a barra de rolagem do produto: FALTA", {}, "FALTA: a barra de rolagem com o desenho do sistema", tirar_o_tema=True)
    caso("o produto de terminal não confere nada", {"src/telas/Filtro.tsx": "<select />\n"}, "",
         luz="# Luz\n\n6. **O tipo e o prazo:** programa de terminal, em uma semana.\n")
    raiz = produto_com_tela(base, "pecas-na-camada")
    escrever(raiz, "src/telas/Filtro.tsx", "<select />\n")
    git(raiz, "add", "-A")
    git(raiz, "commit", "-q", "-m", "front: src/telas/Filtro.tsx\n\nEsteira: entrou")
    texto = "\n".join(conferencia.conferir(raiz, "camada-3")) + "\n---\n" + "\n".join(conferencia.conferir(raiz, "camada-1"))
    em_cima, embaixo = texto.split("\n---\n")
    resultados.append(("a conferência da Camada 3 inclui as peças do visual; a da Camada 1 (antes das bibliotecas), não",
                       "FALTA: peça crua do navegador no produto" in em_cima and "peça crua" not in embaixo, texto))
    return resultados


def casos_do_sorteio(base: Path) -> list[tuple[str, bool, str]]:
    """O programa do sorteio (13/12): grava uma linha por direção, não sorteia duas vezes a mesma, não repete o que já saiu,
    recusa nome estranho e a cara trazida pelo dono, e no produto que já existe sorteia só a disposição."""
    especificacao = importlib.util.spec_from_file_location("sorteio_do_pulso", MOTOR / "ganchos" / "sorteio.py")
    sorteio = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(sorteio)
    conferencia = carregar_a_conferencia()
    resultados = []
    raiz = base / "sorteio-novo"
    escrever(raiz, ".delta-11/luz.md", LUZ_COM_A_CARA)
    primeira, segunda = sorteio.sortear(raiz, "editorial-a", random.Random(1)), sorteio.sortear(raiz, "suico-b", random.Random(1))
    lidas = conferencia.ler_o_sorteio(raiz)
    partes = conferencia.partes_do_sorteio(lidas.get("editorial-a", ""))
    resultados.append(("sorteio: grava a linha da direção com estilo, paleta, fontes e disposição, que a conferência lê",
                       primeira[0] == 0 and set(lidas) == {"editorial-a", "suico-b"} and all(partes.get(k) for k in ("estilo", "paleta", "titulo", "texto", "disposição")),
                       repr((primeira, lidas))))
    outra = conferencia.partes_do_sorteio(lidas.get("suico-b", ""))
    resultados.append(("sorteio: a segunda direção não repete o que saiu para a primeira (com a mesma sorte)",
                       all(partes.get(k) != outra.get(k) for k in ("estilo", "paleta", "fontes", "disposição")), repr(lidas)))
    de_novo = sorteio.sortear(raiz, "editorial-a")
    resultados.append(("sorteio: a direção já sorteada recebe a mesma linha, sem sortear de novo",
                       de_novo[0] == 0 and "já sorteada" in de_novo[1] and conferencia.ler_o_sorteio(raiz) == lidas, repr(de_novo)))
    estranho = sorteio.sortear(raiz, "Ruim!")
    resultados.append(("sorteio: nome de direção estranho é recusado (saída 2), sem gravar", estranho[0] == 2 and conferencia.ler_o_sorteio(raiz) == lidas, repr(estranho)))
    trazida = base / "sorteio-trazida"
    escrever(trazida, "referencias/marca/logo.png", "png")
    escrever(trazida, ".delta-11/luz.md", LUZ_COM_A_CARA + 'Cara trazida pelo dono: referencias/marca/\nConfirmada pelo dono: "ficou do jeito que eu queria"\n')
    recusa = sorteio.sortear(trazida, "clara")
    resultados.append(("sorteio: com a cara trazida pelo dono, não há sorteio (saída 1)",
                       recusa[0] == 1 and not (trazida / ".delta-11/luz/amostras/sorteio.md").exists(), repr(recusa)))
    existente = base / "sorteio-existente"
    escrever(existente, ".delta-11/luz.md", LUZ_COM_A_CARA)
    escrever(existente, "index.html", "<h1>Encomendas</h1>\n")
    so_disposicao = sorteio.sortear(existente, "clara", random.Random(2))
    resultados.append(("sorteio: no produto que já existe, sorteia só a disposição (a cara é a dele)",
                       so_disposicao[0] == 0 and "produto que já existe" in so_disposicao[1] and "fontes" not in so_disposicao[1], repr(so_disposicao)))
    return resultados + casos_do_sorteio_na_impressao_digital(base, sorteio)


def casos_do_sorteio_ao_mesmo_tempo(base: Path, sorteio, digital) -> list[tuple[str, bool, str]]:
    """Rodada 2 da issue #26: sorteios juntos, falha de registro e o hash do que foi gravado. Chamar já na casa de mentira."""
    resultados = []
    raiz = base / "sorteio-junto"
    rel = ".delta-11/luz/amostras/sorteio.md"
    arquivo = raiz / rel
    escrever(raiz, ".delta-11/luz.md", LUZ_COM_A_CARA)
    escrever(raiz, ".delta-11/motor/VERSAO", json.dumps({"id": "ensaio-do-sorteio-junto", "portas": ["claude-code", "codex"]}))
    escrever(raiz, ".codex/hooks.json", "{}\n")
    digital.gravar_base(raiz)
    nomes = [f"direcao-{n:02d}" for n in range(20)]
    programa = str(MOTOR / "ganchos" / "sorteio.py")
    processos = [subprocess.Popen([sys.executable, "-I", "-B", programa, nome], cwd=raiz, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for nome in nomes]
    saidas = [(p.communicate(), p.returncode) for p in processos]
    gravado = arquivo.read_text(encoding="utf-8")
    perdidas = [n for n in nomes if f"- {n}:" not in gravado]
    avisadas = [s for s in saidas if s[1] != 0 or b"ATEN" in s[0][0] or s[0][1]]
    resultados.append(("sorteio: 20 ao mesmo tempo não perdem linha", not perdidas, repr(perdidas)))
    resultados.append(("sorteio: 20 ao mesmo tempo, nenhum aviso", not avisadas and digital.comparar(raiz) == [], repr((avisadas[:2], digital.comparar(raiz)))))
    resultados.append(("sorteio: a tranca não fica para trás", not list(arquivo.parent.glob("*.tranca")), ""))

    registrar_de_verdade, antes = digital.registrar_gravados_pelo_motor, arquivo.read_bytes()

    def falhar(*_):
        raise TimeoutError("a foto da impressão digital está ocupada")

    digital.registrar_gravados_pelo_motor = falhar
    try:
        primeiro = sorteio.sortear(raiz, "falhou")
    finally:
        digital.registrar_gravados_pelo_motor = registrar_de_verdade
    resultados.append(("sorteio: a falha de registro não deixa o arquivo diferente da foto", primeiro[0] == 1 and arquivo.read_bytes() == antes
                       and "rode o mesmo comando" in primeiro[1] and digital.comparar(raiz) == [], repr((primeiro, digital.comparar(raiz)))))
    segundo = sorteio.sortear(raiz, "falhou")
    resultados.append(("sorteio: depois de uma falha de registro, o seguinte grava sem culpar ninguém", segundo[0] == 0
                       and "ATENÇÃO" not in segundo[1] and digital.comparar(raiz) == [], repr((segundo, digital.comparar(raiz)))))

    escrever_texto, escrever_bytes = Path.write_text, Path.write_bytes

    def mudar_logo_depois(original):
        def escrita(caminho, dados, *args, **kwargs):
            feito = original(caminho, dados, *args, **kwargs)
            if caminho.name == "sorteio.md":
                with open(caminho, "ab") as fim:
                    fim.write(b"- torta: mudada logo depois\n")
            return feito
        return escrita

    Path.write_text, Path.write_bytes = mudar_logo_depois(escrever_texto), mudar_logo_depois(escrever_bytes)
    try:
        sorteio.sortear(raiz, "janela")
    finally:
        Path.write_text, Path.write_bytes = escrever_texto, escrever_bytes
    resultados.append(("sorteio: registra o que gravou, não o que mudou no disco logo depois", digital.comparar(raiz) == [f"{rel} mudou"],
                       repr(digital.comparar(raiz))))
    if os.name != "nt" and os.geteuid() != 0:  # sem permissão de escrita (no Windows, a permissão de pasta não se tira assim)
        arquivo.parent.chmod(0o555)
        try:
            inicio = time.time()
            sem_permissao = sorteio.sortear(raiz, "sem-permissao")
            demora = time.time() - inicio
            ja_sorteada = sorteio.sortear(raiz, nomes[0])
        finally:
            arquivo.parent.chmod(0o755)
        arquivo.chmod(0o000)
        try:
            sem_leitura = sorteio.sortear(raiz, "sem-leitura")
        finally:
            arquivo.chmod(0o644)
        resultados.append(("sorteio: sem permissão de escrita, diz a causa e não espera", sem_permissao[0] == 1 and demora < 2
                           and "permissão" in sem_permissao[1] and "outro sorteio" not in sem_permissao[1], f"{demora:.1f} s {sem_permissao}"))
        resultados.append(("sorteio: sem permissão de escrita, a direção já sorteada ainda mostra a linha dela", ja_sorteada[0] == 0
                           and f"- {nomes[0]}:" in ja_sorteada[1] and "já sorteada" in ja_sorteada[1], repr(ja_sorteada)))
        resultados.append(("sorteio: sem permissão de leitura, a mensagem fala em ler, não só em gravar", sem_leitura[0] == 1
                           and "ler" in sem_leitura[1].split("(")[0].split(), repr(sem_leitura)))
    repositorio = base / "sorteio-ignorar"
    repositorio.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repositorio, check=True)
    especificacao = importlib.util.spec_from_file_location("instalar_para_o_sorteio", MOTOR / "ferramentas" / "instalar.py")
    instalar = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(instalar)
    (repositorio / ".gitignore").write_text("\n".join(instalar.IGNORAR_NO_GIT) + "\n", encoding="utf-8")
    sobra = digital.Tranca(repositorio / rel).caminho.relative_to(repositorio).as_posix()
    ignorada = subprocess.run(["git", "check-ignore", "-q", "--no-index", sobra], cwd=repositorio).returncode == 0
    resultados.append(("sorteio: a tranca que sobrar de um processo morto não vai para o git", ignorada, sobra))
    return resultados


def casos_do_sorteio_na_impressao_digital(base: Path, sorteio) -> list[tuple[str, bool, str]]:
    """A issue #26 no sorteio: o `sorteio.md` que ele grava entra na foto da impressão digital, sem calar o que foi mudado por fora."""
    resultados = []
    casa, raiz = base / "sorteio-casa", base / "sorteio-com-foto"
    escrever(casa, ".pulso-de-mentira", "")
    casa_de_antes = os.environ.get("DELTA11_PULSO_CASA")
    os.environ["DELTA11_PULSO_CASA"] = str(casa)
    try:
        sys.path.insert(0, str(MOTOR / "ganchos"))
        import impressao_digital as digital
        rel = ".delta-11/luz/amostras/sorteio.md"
        arquivo = raiz / rel
        escrever(raiz, ".delta-11/luz.md", LUZ_COM_A_CARA)
        sorteio.sortear(raiz, "desligada")
        resultados.append(("sorteio: com a impressão digital desligada, não cria foto", not (casa / ".delta-11").exists(), ""))
        arquivo.unlink()
        escrever(raiz, ".delta-11/motor/VERSAO", json.dumps({"id": "ensaio-do-sorteio", "portas": ["claude-code", "codex"]}))
        escrever(raiz, ".codex/hooks.json", "{}\n")
        digital.gravar_base(raiz)
        primeiro = sorteio.sortear(raiz, "clara")
        resultados.append(("sorteio: o `sorteio.md` novo entra na foto", primeiro[0] == 0 and rel in digital.ler_registro(raiz)["arquivos"],
                           repr(primeiro)))
        segundo = sorteio.sortear(raiz, "escura")
        resultados.append(("sorteio: o sorteio seguinte não é acusado", segundo[0] == 0 and digital.comparar(raiz) == [], repr(digital.comparar(raiz))))
        arquivo.write_text(arquivo.read_text(encoding="utf-8") + "- torta: mudada por fora\n", encoding="utf-8")
        terceiro = sorteio.sortear(raiz, "nova")
        resultados.append(("sorteio: o `sorteio.md` mudado por fora continua acusado depois de outro sorteio, e a saída diz",
                           digital.comparar(raiz) == [f"{rel} mudou"] and "não registrei" in terceiro[1], repr((terceiro, digital.comparar(raiz)))))
        arquivo.unlink()
        quarto = sorteio.sortear(raiz, "outra")
        resultados.append(("sorteio: o `sorteio.md` apagado por fora não é calado pelo sorteio", digital.comparar(raiz) == [f"{rel} mudou"]
                           and "não registrei" in quarto[1], repr((quarto, digital.comparar(raiz)))))
        digital.caminho_do_registro(raiz).write_text("estragada", encoding="utf-8")
        quinto = sorteio.sortear(raiz, "quinta")
        resultados.append(("sorteio: sem conseguir registrar, sai com 1, mostra a linha e diz o que falhou",
                           quinto[0] == 1 and "quinta:" in quinto[1] and "impressão digital" in quinto[1], repr(quinto)))
        resultados += casos_do_sorteio_ao_mesmo_tempo(base, sorteio, digital)
    finally:
        if casa_de_antes is None:
            os.environ.pop("DELTA11_PULSO_CASA", None)
        else:
            os.environ["DELTA11_PULSO_CASA"] = casa_de_antes
    return resultados


def casos_da_contagem_de_devolucoes(base: Path) -> list[tuple[str, bool, str]]:
    """12/12: a conferência conta as devoluções do Inspetor (`gargalo_e_retrabalho`) também quando a linha vem em negrito e com o motivo depois
    do nome do arquivo, ou sem acento; e não conta a frase que só cita as palavras no meio do texto."""
    resultados = []

    def contadas(nome: str, linhas_do_inspetor: dict[str, str], quantas: int) -> None:
        pasta_do_caso = base / f"devolucoes-{len(resultados):02d}"
        pasta_do_caso.mkdir()
        raiz = produto_de_mentira(pasta_do_caso)
        for arquivo, texto in linhas_do_inspetor.items():
            escrever(raiz, f".delta-11/quadro/camada-2/linhas/{arquivo}", texto)
        saida = "\n".join(conferencia.conferir(raiz, "camada-2"))
        resultados.append((nome, f", {quantas} devolução(ões) do Inspetor," in saida, saida))
    contadas("12/12 a devolução em negrito e com o motivo depois do arquivo (`**Devolver para correção:** src/a.js (achado 1: ...)`) conta",
             {"inspetor-1.md": "**Devolver para correção:** src/a.js (achado 1: o botão não aparece no celular)\n"}, 1)
    contadas("12/12 a devolução sem acento (`Devolver para correcao: src/a.js`) conta", {"inspetor-1.md": "Devolver para correcao: src/a.js\n"}, 1)
    contadas("12/12 o negrito pode fechar antes dos dois-pontos, e a linha pode vir numa lista: `- **Devolver para correção**: src/b.js` conta",
             {"inspetor-1.md": "- **Devolver para correção**: src/b.js\n"}, 1)
    contadas("12/12 as três formas, em linhas de dois Inspetores, somam 3; a frase que só cita as palavras no meio do texto não conta",
             {"inspetor-1.md": "**Devolver para correção:** src/a.js (achado 1: x)\nDevolver para correcao: src/b.js\nNão preciso Devolver para correção: nada.\n",
              "inspetor-2.md": "Devolver para correção: src/c.js\n"}, 3)
    contadas("12/12 uma linha com dois arquivos (`Devolver para correção: src/a.js, src/b.js`) conta 2, como a esteira que barra cada um",
             {"inspetor-1.md": "Devolver para correção: src/a.js, src/b.js\n"}, 2)
    contadas("12/12 uma linha com três arquivos, entre crases, um deles com o motivo entre parênteses, conta 3",
             {"inspetor-1.md": "- **Devolver para correção:** `src/a.js`, src/b.js (achado 1: o botão some no celular; ver c.d), `src/c.js`\n"}, 3)
    contadas("12/12 uma linha sem nenhum arquivo reconhecível (só o motivo) segue contando 1",
             {"inspetor-1.md": "Devolver para correção: o botão de pagar não abre no celular.\n"}, 1)
    contadas("12/12 os arquivos separados por `;`, ou por espaço, e o nome curto que é o fim de outro (`c.js` junto de `src/c.js`) não conta duas vezes",
             {"inspetor-1.md": "Devolver para correção: src/a.js; src/b.js\nDevolver para correção: src/c.js c.js src/c.js\n"}, 3)
    return resultados


def casos_dos_relatos_mistos(base: Path) -> list[tuple[str, bool, str]]:
    """26/12: o relato guarda a saída inteira dos comandos do produto, e o produto pode imprimir uma linha que começa por RECUSOU, ENTROU ou
    AGUARDANDO REVISÃO. O veredito é só a última linha: cada caso põe um relato misto na Camada 2 (que já tem o teste vermelho recusado)."""
    espera = ("AGUARDANDO REVISÃO: nada entrou ainda; falta a revisão do Inspetor desta versão. Pedido de revisão: x.md (o CRONOS o entrega ao "
              "Inspetor). Versão para conferir: aaaaaaa/bbbbbbb\n")
    antiga = espera.replace("AGUARDANDO REVISÃO: nada entrou ainda; ", "RECUSOU: ")
    def saida(linha: str, codigo: int = 0) -> str:
        return f"esteira do Delta-11\n$ testar\n{linha.rstrip()}\n(código {codigo})\n"
    plantado, sem_plantado = "OK: a esteira recusou o teste vermelho plantado (", "FALTA: nenhum relato desta camada mostra a esteira recusando o teste vermelho"
    # (o caso, os relatos, tira o teste vermelho do molde?, ENTROU, RECUSOU, AGUARDANDO REVISÃO, recusas no retrabalho, o que tem de haver, o que não pode)
    casos = (
        ("a espera, com uma linha RECUSOU na saída do produto, não é recusa, retrabalho nem motivo repetido",
         [saida("RECUSOU: cartão sem saldo") + espera, saida("RECUSOU: cartão sem saldo") + antiga], False, (0, 1, 2, 0), plantado, "repetido"),
        ("o ENTROU, com a linha da espera (nova ou antiga) ou RECUSOU na saída do produto, conta uma vez só, como entrada",
         [saida(espera) + ENTREGA_QUE_ENTROU, saida(antiga) + ENTREGA_QUE_ENTROU,
          saida("RECUSOU: teste vermelho: x") + ENTREGA_QUE_ENTROU.replace("ENTROU", "ALERTA: a publicação falhou\nENTROU")],
         False, (3, 1, 0, 0), plantado, "repetido"),
        ("o teste vermelho plantado, com a linha da espera na saída do produto, continua OK",
         [saida(espera, 1) + "RECUSOU: teste vermelho: FAILED\n"], True, (0, 1, 0, 0), plantado, "FALTA: nenhum relato"),
        ("a recusa por choque, com a linha da espera e outro RECUSOU na saída do produto, é recusa, e o motivo repetido é o do veredito",
         [saida(espera + "RECUSOU: cartão sem saldo", 1) + "RECUSOU: choque com outra entrega\n"] * 2, False, (0, 3, 0, 2),
         "INFORMA: repetido 2 vezes (esteira): choque com outra entrega", "cartão"),
        ("o relato cortado, sem veredito, não conta em lugar nenhum, diga o que disser a saída do produto",
         [saida("ENTROU no carrinho"), saida("RECUSOU: teste vermelho: x")], True, (0, 0, 0, 0), sem_plantado, "repetido"),
        ("relatos comuns: o teste vermelho com a saída dos testes antes dele dá OK",
         [saida("1 falhou", 1) + "RECUSOU: teste vermelho: FAILED\n"], True, (0, 1, 0, 0), plantado, "FALTA: nenhum relato"),
        ("relatos comuns: só outra recusa, sem teste vermelho plantado, dá FALTA",
         [saida("tudo certo") + "RECUSOU: src/a.js está fora do seu território\n"], True, (0, 1, 0, 1), sem_plantado, plantado),
    )
    resultados = []
    for i, (nome, relatos, sem_o_vermelho, contas, tem, nao_tem) in enumerate(casos):
        (base / f"relato-misto-{i}").mkdir()
        raiz = produto_de_mentira(base / f"relato-misto-{i}")
        if sem_o_vermelho:
            (raiz / ".delta-11/esteira/shield-2026-11-27-151200-001.log").unlink()
        for n, relato in enumerate(relatos):
            escrever(raiz, f".delta-11/esteira/front-2026-11-27-1514{n:02d}-001.log", relato)
        texto = "\n".join(conferencia.conferir(raiz, "camada-2"))
        certo = ("INFORMA: esteira nesta camada: %d ENTROU, %d RECUSOU, %d AGUARDANDO REVISÃO (" % contas[:3] in texto
                 and f"retrabalho da camada: {contas[3]} recusa(s) da esteira" in texto and tem in texto and nao_tem not in texto)
        resultados.append((f"26/12 {nome}", certo, texto))
    return resultados


def casos_do_que_nao_e_entrega(base: Path) -> list[tuple[str, bool, str]]:
    """26/12: publicar, conferir no GitHub, ligar o remoto, criar, retomar ou só descartar cópia também deixam relato, e não são entrega: não
    somam em ENTROU, em RECUSOU nem no retrabalho. E o estado só cita o que o veredito do fim diz que entrou."""
    comeco = "esteira do Delta-11 v7, 2026-11-27T15:14:00, em /produto\n"
    def do_modo(modo: str) -> str:
        return f"{comeco}modo: {modo} (não é entrega)\n"
    resultados = []
    def somadas(nome: str, relatos: dict[str, str], contas: tuple[int, int, int, int], nao_tem: str = "repetido") -> Path:
        pasta = base / f"nao-e-entrega-{len(resultados)}"
        pasta.mkdir()
        raiz = produto_de_mentira(pasta)
        for n, (papel, relato) in enumerate(relatos.items()):
            escrever(raiz, f".delta-11/esteira/{papel.split('/')[0]}-2026-11-27-1514{n:02d}-001.log", relato)
        texto = "\n".join(conferencia.conferir(raiz, "camada-2"))
        # o molde já tem 1 RECUSOU (o teste vermelho plantado)
        certo = (f"INFORMA: esteira nesta camada: {contas[0]} ENTROU, {contas[1] + 1} RECUSOU, {contas[2]} AGUARDANDO REVISÃO (" in texto
                 and f"retrabalho da camada: {contas[3]} recusa(s) da esteira" in texto and nao_tem not in texto)
        resultados.append((f"26/12 {nome}", certo, texto))
        return raiz
    somadas("a publicação que espera o GitHub e a conferência do GitHub não somam, entrem ou recusem",
            {"publicar/1": comeco + "Publicado\nENTROU\n", "publicar/2": comeco + "RECUSOU: sem rede\n", "publicar/3": comeco + "RECUSOU: sem rede\n",
             "automacao/1": comeco + "ENTROU\n", "automacao/2": comeco + "RECUSOU: teste vermelho: x\n"}, (0, 0, 0, 0))
    somadas("o ENTROU sem commit (a cópia criada ou retomada, o remoto ligado, só o descarte), também no relato de antes, não é entrada",
            {"cronos/1": comeco + "cópia criada: a\nCAMINHO: .claude/worktrees/a\nENTROU\n", "cronos/2": comeco + "cópia retomada: a\nENTROU\n",
             "back/1": comeco + "remoto ligado: x\nENTROU\n", "front/1": comeco + "descartou 1 cópia(s)\nENTROU\n"}, (0, 0, 0, 0))
    somadas("a recusa de um modo que não é entrega não é recusa, retrabalho nem motivo repetido",
            {f"back/{n}": do_modo(modo) + "RECUSOU: o mesmo motivo\n" for n, modo in
             enumerate(("--nova-copia", "--retomar", "--remoto", "--descartar", "--impressao", "--testar-pasta", "--testar-quadro"))}, (0, 0, 0, 0))
    entrega = comeco + "$ testar\nmodo: --remoto (não é entrega)\n(código 0)\n"
    raiz = somadas("a entrega de verdade segue somando: a que entrou, a encerrada depois do commit, a recusada e a que espera, mesmo com a linha do modo na saída do produto",
            {"front/1": entrega + "  - src/entrou.js\n" + ENTREGA_QUE_ENTROU,
             "front/2": entrega + "ENTROU: commit aaaaaaaaaa; a esteira foi encerrada de fora (sinal 15) logo depois\n",
             "front/3": entrega + "RECUSOU: nenhuma mudança nos arquivos entregues\n",
             "front/4": entrega + "AGUARDANDO REVISÃO: nada entrou ainda; falta a revisão do Inspetor desta versão\n",
             "back/1": comeco + "$ testar\n  - src/recusado.js\nENTROU no carrinho\n(código 1)\nRECUSOU: teste vermelho: x\n",
             "cronos/1": comeco + "  - src/copia.js\nENTROU\n"}, (2, 2, 1, 1))
    falhou_depois = ("ENTROU: commit aaaaaaaaaa; depois do commit falhou a etapa `enviar ao remoto`: a pasta não está em nenhum ramo; o que vinha depois "
                     "dela não rodou. Não entregue de novo\n")
    somadas("a entrega que entrou e falhou numa etapa depois do commit é entrada, não recusa, retrabalho nem motivo repetido",
            {"front/1": entrega + falhou_depois, "front/2": entrega + falhou_depois}, (2, 0, 0, 0))
    relatos = sorted((raiz / ".delta-11/esteira").glob("*-2026-11-27-1514*.log"))
    codigo, rascunho = rodar_a_conferencia(raiz, "--rascunho-do-estado", "camada-2")
    entradas = [l.split(" (entrou e depois falhou", 1)[0]  # 27/12 (e): a nota da falha depois do commit vai ao lado do nome
                for l in rascunho.split("## O que entrou nesta camada", 1)[-1].split("##", 1)[0].splitlines() if l.startswith("- ")]
    resultados.append(("26/12 o rascunho do estado só põe em \"O que entrou\" o relato com o veredito ENTROU no fim e que é entrega",
                       codigo == 0 and entradas == ["- front-2026-11-27-151400-001.log", "- front-2026-11-27-151401-001.log"], rascunho))
    citados = "\n".join(conferencia.conferir_o_estado("nada citado", relatos))
    resultados.append(("26/12 o estado só é cobrado pelos arquivos da entrega que entrou, não pelos da recusada que imprimiu ENTROU",
                       "o estado não cita: src/entrou.js." in citados, citados))
    return resultados


def casos_do_curador(base: Path) -> list[tuple[str, bool, str]]:
    """19/12, o curador do produto: a conferência junta os motivos de recusa que se repetem na camada (sem os números, caminhos e versões que
    mudam de uma entrega a outra), mostra só os de 2 vezes ou mais, no máximo 5, deixa fora o teste vermelho plantado, leva as linhas ao
    rascunho do estado; e confere o tamanho do caderno de lições (`licoes_max`), só informando."""
    resultados = []
    pasta_do_caso = base / "curador"
    pasta_do_caso.mkdir()
    raiz = produto_de_mentira(pasta_do_caso)
    escrever(raiz, ".delta-11/esteira/front-2026-11-27-151300-001.log", "esteira do Delta-11\nRECUSOU: não consegui pôr src/a.js no commit\n")
    escrever(raiz, ".delta-11/esteira/front-2026-11-27-151400-001.log", "esteira do Delta-11\nRECUSOU: não consegui pôr src/b/c.ts no commit\n")
    escrever(raiz, ".delta-11/esteira/back-2026-11-27-151500-001.log",
             "RECUSOU: 2 problemas nesta entrega, todos de uma vez: (1) não consegui pôr api/x.py no commit | (2) o computador está sem espaço para montar (3.1 GB livres)\n")
    escrever(raiz, ".delta-11/esteira/back-2026-11-27-151600-001.log", "RECUSOU: o computador está sem espaço para montar (2.0 GB livres)\n")
    escrever(raiz, ".delta-11/esteira/back-2026-11-27-151700-001.log", "RECUSOU: outra mudança entrou enquanto o remoto era trazido; entregue de novo\n")
    escrever(raiz, ".delta-11/esteira/shield-2026-11-27-151800-001.log", "RECUSOU: teste vermelho: FAILED\n")
    escrever(raiz, ".delta-11/quadro/camada-2/linhas/inspetor-1.md", "Devolver para correção: src/a.js (o botão some no celular)\n")
    escrever(raiz, ".delta-11/quadro/camada-2/linhas/inspetor-2.md", "Devolver para correção: src/b.js (o botão some no celular)\n")
    texto = "\n".join(conferencia.conferir(raiz, "camada-2"))
    resultados.append(("19/12 o mesmo motivo com arquivos diferentes vira um só, e conta também dentro de uma recusa com vários problemas (3 vezes)",
                       "INFORMA: repetido 3 vezes (esteira): não consegui pôr <arquivo> no commit" in texto, texto))
    resultados.append(("19/12 o motivo com números diferentes (os GB livres) vira um só (2 vezes)",
                       "INFORMA: repetido 2 vezes (esteira): o computador está sem espaço para montar (N GB livres)" in texto, texto))
    resultados.append(("19/12 a devolução do Inspetor repetida em dois arquivos aparece, com o nome das linhas",
                       "INFORMA: repetido 2 vezes (Inspetor): <arquivo> (o botão some no celular) (em: inspetor-1.md, inspetor-2.md)" in texto, texto))
    resultados.append(("19/12 o que apareceu uma vez só e o teste vermelho plantado ficam fora; o maior vem primeiro",
                       "outra mudança entrou" not in texto and "teste vermelho" not in texto.split("retrabalho da camada")[1].split("\n", 1)[1]
                       and texto.index("repetido 3 vezes") < texto.index("repetido 2 vezes"), texto))
    codigo, rascunho = rodar_a_conferencia(raiz, "--rascunho-do-estado", "camada-2")
    resultados.append(("19/12 as linhas `repetido N vezes` vão ao rascunho do estado, que o Documentador separa",
                       codigo == 0 and "- INFORMA: repetido 3 vezes (esteira)" in rascunho, rascunho))
    for i in range(7):
        escrever(raiz, f".delta-11/esteira/vault-2026-11-27-1520{i:02d}-001.log", f"RECUSOU: motivo diferente número {chr(97 + i)}{chr(97 + i)} um\n")
        escrever(raiz, f".delta-11/esteira/vault-2026-11-27-1521{i:02d}-001.log", f"RECUSOU: motivo diferente número {chr(97 + i)}{chr(97 + i)} um\n")
    texto = "\n".join(conferencia.conferir(raiz, "camada-2"))
    resultados.append(("19/12 no máximo 5 linhas de repetidos; o resto vira uma linha que diz quantos ficaram fora",
                       texto.count("INFORMA: repetido ") == 5 and "INFORMA: mais 5 motivo(s) repetido(s)" in texto, texto))
    (base / "espera-do-inspetor").mkdir()
    espera = produto_de_mentira(base / "espera-do-inspetor")
    antes = re.search(r"INFORMA: esteira nesta camada: (\d+) ENTROU, (\d+) RECUSOU, (\d+) AGUARDANDO REVISÃO \(", "\n".join(conferencia.conferir(espera, "camada-2")))
    fim = "falta a revisão do Inspetor desta versão. Pedido de revisão: .delta-11/esteira/revisao/front-1.md (o CRONOS o entrega ao Inspetor). Versão para conferir: aaaaaaa/bbbbbbb\n"
    escrever(espera, ".delta-11/esteira/front-2026-11-27-151300-001.log", "esteira do Delta-11\nRECUSOU: " + fim)  # o relato de antes de 26/12
    escrever(espera, ".delta-11/esteira/front-2026-11-27-151400-001.log", "esteira do Delta-11\nAGUARDANDO REVISÃO: nada entrou ainda; " + fim)
    escrever(espera, ".delta-11/esteira/front-2026-11-27-151500-001.log", "esteira do Delta-11\nRECUSOU: não consegui pôr src/a.js no commit\n")
    texto = "\n".join(conferencia.conferir(espera, "camada-2"))
    depois = re.search(r"INFORMA: esteira nesta camada: (\d+) ENTROU, (\d+) RECUSOU, (\d+) AGUARDANDO REVISÃO \(", texto)
    resultados.append(("26/12 a espera do Inspetor, no relato novo e no antigo, tem a contagem dela, fora do RECUSOU",
                       bool(antes and depois) and [int(d) - int(a) for a, d in zip(antes.groups(), depois.groups())] == [0, 1, 2], texto))
    resultados.append(("26/12 a espera do Inspetor não conta como recusa no retrabalho nem como motivo repetido",
                       "retrabalho da camada: 1 recusa(s) da esteira" in texto and "repetido" not in texto, texto))
    resultados.append(("27/12 (Tarefa 9) a conferência traz as cinco contas do programa de medidas, para o Selador somar no selo, com a mesma recusa do retrabalho",
                       "INFORMA: 1. Tempo:" in texto and "INFORMA: 5. Falhas:" in texto and "de execução 1 (1 recusa(s) da esteira" in texto, texto))
    resultados += casos_dos_relatos_mistos(base)
    resultados += casos_do_que_nao_e_entrega(base)
    (base / "curador-limpo").mkdir()
    limpo = produto_de_mentira(base / "curador-limpo")
    texto = "\n".join(conferencia.conferir(limpo, "camada-2"))
    resultados.append(("19/12 sem repetição, nenhuma linha `repetido`", "repetido" not in texto, texto))
    valores = json.loads((limpo / ".delta-11/motor/valores.json").read_text(encoding="utf-8"))
    valores["valores"]["licoes_max"] = [20, "palavras"]
    escrever(limpo, ".delta-11/motor/valores.json", json.dumps(valores))
    escrever(limpo, ".delta-11/licoes.md", "uma lição curta\n")
    texto = "\n".join(conferencia.conferir(limpo, "camada-2"))
    resultados.append(("19/12 o caderno de lições dentro de `licoes_max` sai OK", "OK: as lições do produto com 3 palavras (limite `licoes_max`: 20)" in texto, texto))
    escrever(limpo, ".delta-11/licoes.md", " ".join(["lição"] * 30) + "\n")
    codigo = conferencia.main(["camada-2"], limpo)
    texto = "\n".join(conferencia.conferir(limpo, "camada-2"))
    resultados.append(("19/12 o caderno acima de `licoes_max` só INFORMA (não trava o selo: o Documentador escreve depois dele)",
                       "INFORMA: as lições do produto com 30 palavras" in texto and "FALTA: as lições" not in texto and codigo == 0, texto))
    return resultados


def casos_das_quatro_regras(base: Path) -> list[tuple[str, bool, str]]:
    """23/12: o que valia só como texto e virou programa. O arquivo de estado contra `estado_max`, cada aviso contra `aviso_max` e cada aviso de
    produto contra `produto_max` (os três INFORMA: não são um dos seis casos que bloqueiam o selo), e o tamanho declarado na abertura contra os
    sinais com "sim" (FALTA quando o declarado é menor: o produto iria pelo caminho errado). Os nomes dos sinais vêm do modelo de verdade."""
    resultados = []
    (base / "quatro-regras").mkdir()
    raiz = produto_de_mentira(base / "quatro-regras")
    conferencia = carregar_a_conferencia()
    valores = json.loads((raiz / ".delta-11/motor/valores.json").read_text(encoding="utf-8"))
    valores["valores"].update({"estado_max": [50, "tokens"], "aviso_max": [3, "linhas"], "produto_max": [40, "tokens"], "sinais_medio_max": [2, "sinais"],
                               "luz_max": [400, "palavras"]})
    escrever(raiz, ".delta-11/motor/valores.json", json.dumps(valores))
    escrever(raiz, ".delta-11/motor/modelos/tamanho.md", (REGRAS / "modelos" / "tamanho.md").read_text(encoding="utf-8"))
    escrever(raiz, ".delta-11/motor/modelos/linha.md", (MOTOR / "modelos" / "linha.md").read_text(encoding="utf-8"))

    nomes, fortes = conferencia.sinais_do_modelo(raiz)
    resultados.append(("os sete sinais e os dois que sozinhos dão grande são lidos do modelo do tamanho de verdade",
                       nomes == ["Quem usa", "Dinheiro", "Dados de outros", "Ação sem volta", "Partes", "De fora", "Sempre no ar"]
                       and fortes == ["Dinheiro", "Ação sem volta"], repr((nomes, fortes))))

    assinado = "# Estado\nDecidido não fazer: nada\nCritério da próxima: a Luz\nAssinado: Documentador\n"
    escrever(raiz, ".delta-11/estado/camada-2.md", assinado)
    _, curto = rodar_a_conferencia(raiz, "camada-2")
    escrever(raiz, ".delta-11/estado/camada-2.md", assinado + " ".join(["decisão"] * 60) + "\n")
    codigo, comprido = rodar_a_conferencia(raiz, "camada-2")
    certo = ("OK: o arquivo de estado com cerca de" in curto and "INFORMA: o arquivo de estado com cerca de" in comprido
             and "preservando o sentido das decisões e o critério literal" in comprido and codigo == 0)
    resultados.append(("o arquivo de estado acima de `estado_max` sai INFORMA (não bloqueia o selo), e dentro dele sai OK", certo, comprido))
    escrever(raiz, ".delta-11/estado/camada-2.md", assinado)

    molde = (MOTOR / "modelos" / "linha.md").read_text(encoding="utf-8")
    escrever(raiz, ".delta-11/quadro/camada-2/linhas/back-1.md", molde)  # a linha que ainda é só o molde: nada a medir
    quadro_da_camada = raiz / ".delta-11/quadro/camada-2/quadro.md"  # o pedido `PARA CRONOS:` com destino: sem ele, o fechamento dá FALTA (Tarefa 7)
    escrever(raiz, ".delta-11/quadro/camada-2/quadro.md", (quadro_da_camada.read_text(encoding="utf-8") if quadro_da_camada.is_file() else "")
             + "\n## Pedidos dos agentes\n\n| Linha de quem pediu | O que pediu | Arquivo comum, se for | Destino |\n|---|---|---|---|\n| front-1 | a tela pronta | | anotado |\n")
    escrever(raiz, ".delta-11/quadro/camada-2/linhas/front-1.md",
             "# Linha\n\n## Aviso de produto (Construtor, ao terminar ou encerrar)\n\n- O que fiz: a tela de entrada\n- Onde está (arquivos): src/app.js\n\n"
             "## Avisos\n\nPARA CRONOS: a tela pronta\nem src/app.js\n\nPARA SELADOR: falta o teste do botão\n")
    _, dentro = rodar_a_conferencia(raiz, "camada-2")
    escrever(raiz, ".delta-11/quadro/camada-2/linhas/front-1.md",
             "# Linha\n\n## Aviso de produto (Construtor, ao terminar ou encerrar)\n\n- O que fiz: " + " ".join(["contei"] * 40) + "\n\n"
             "## Avisos\n\nPARA CRONOS: a tela pronta\nem src/app.js\nfalta o botão\ne falta o teste\n\nPARA SELADOR: falta o teste do botão\n")
    codigo, fora = rodar_a_conferencia(raiz, "camada-2")
    certo = ("OK: nenhum aviso do quadro e das linhas passa de `aviso_max` (3 linhas; 2 lido(s))" in dentro
             and "OK: nenhum aviso de produto das linhas passa de `produto_max` (40 tokens; 1 lido(s))" in dentro
             and "INFORMA: aviso acima de `aviso_max`" in fora and "front-1.md (PARA CRONOS, 4 linhas)" in fora
             and "INFORMA: aviso de produto acima de `produto_max`" in fora and "back-1.md" not in fora and codigo == 0)
    resultados.append(("o aviso com mais linhas que `aviso_max` e o aviso de produto acima de `produto_max` saem INFORMA, e o molde sem preencher não conta",
                       certo, dentro + fora))

    def abertura_da_camada_1(tamanho: str, sinais: dict[str, str]) -> None:
        escrever(raiz, ".delta-11/quadro/camada-1/abertura.md", "# Abertura\n\n## Caminho (do modelo do tamanho)\n\n"
                 + "".join(f"- {nome}: {sinais.get(nome, 'não')} (o dono contou)\n" for nome in nomes) + f"\nTamanho: {tamanho}.\n")
    abertura_da_camada_1("médio", {"Quem usa": "sim", "Dinheiro": "sim"})
    codigo, menor = rodar_a_conferencia(raiz, "camada-1")
    abertura_da_camada_1("grande", {"Quem usa": "sim", "Dinheiro": "sim"})
    _, cobre = rodar_a_conferencia(raiz, "camada-1")
    abertura_da_camada_1("grande", {"Quem usa": "sim"})
    _, maior = rodar_a_conferencia(raiz, "camada-1")
    certo = (codigo == 1 and "FALTA: a abertura declara o tamanho médio, e os sinais com \"sim\" na abertura (Quem usa, Dinheiro) dão grande" in menor
             and "OK: o tamanho declarado (grande) cobre os sinais na abertura (2 com \"sim\")" in cobre
             and "INFORMA: a abertura declara o tamanho grande, maior que o que os sinais na abertura dão (médio)" in maior)
    resultados.append(("o tamanho declarado menor que o dos sinais com sim sai FALTA, o que cobre sai OK e o maior sai INFORMA", certo, menor + cobre + maior))

    abertura_da_camada_1("pequeno", {"Ação sem volta": "a confirmar", "Quem usa": "sim", "Partes": "sim", "De fora": "sim"})
    _, texto = rodar_a_conferencia(raiz, "camada-1")
    certo = ("INFORMA: sinal do tamanho sem \"sim\" ou \"não\" na abertura: Ação sem volta." in texto
             and "FALTA: a abertura declara o tamanho pequeno, e os sinais com \"sim\" na abertura (Quem usa, Partes, De fora) dão grande" in texto)
    resultados.append(("o sinal sem sim nem não sai INFORMA, e mais sinais com sim que `sinais_medio_max` dão grande", certo, texto))

    escrever(raiz, ".delta-11/luz.md", "# Luz\n\n## 9. O tamanho\n\n| Sinal | Resposta |\n|---|---|\n"
             + "".join(f"| {nome} | {'Sim: o dono vende por ela' if nome == 'Dinheiro' else 'Não: fica para outro produto'} |\n" for nome in nomes) + "\nTamanho: grande.\n")
    escrever(raiz, ".delta-11/quadro/camada-2/abertura.md", "# Abertura\n\nAberta: 2026-11-27 15:04. Tamanho: médio.\n")
    _, pela_luz = rodar_a_conferencia(raiz, "camada-2")
    certo = "FALTA: a abertura declara o tamanho médio, e os sinais com \"sim\" na Luz (Dinheiro) dão grande" in pela_luz
    resultados.append(("a abertura que copia um tamanho menor que o dos sinais da Luz sai FALTA", certo, pela_luz))

    # regra nova vale para o que já passou: a Camada 1 selada com o tamanho menor que os próprios sinais deve; a que cobre, não
    escrever(raiz, ".delta-11/luz.md", "uma Luz curta\n")
    escrever(raiz, ".delta-11/quadro/camada-2/abertura.md", "# Abertura\n\nAberta: 2026-11-27 15:04. Tamanho: pequeno.\n")
    escrever(raiz, ".delta-11/quadro/camada-3/abertura.md", "# Abertura\n\nTamanho: pequeno.\n")
    abertura_da_camada_1("pequeno", {"Quem usa": "sim"})
    deve = conferencia.camadas_que_devem(raiz)
    abertura_da_camada_1("médio", {"Quem usa": "sim"})
    nao_deve = conferencia.camadas_que_devem(raiz)
    certo = (any(numero == 1 and any("declara o tamanho pequeno" in f for f in faltas) for numero, faltas in deve)
             and "modelos/tamanho.md" in conferencia.dizer_o_que_devem(deve)
             and not any("declara o tamanho" in f for _, faltas in nao_deve for f in faltas))
    resultados.append(("a Camada 1 que passou com o tamanho menor que os próprios sinais deve, e a que cobre os sinais não deve por isso", certo, repr((deve, nao_deve))))
    return resultados


def link_folder(alvo: Path, onde: Path) -> None:
    """A ligação de pasta de cada sistema: no Windows, a junção, que não pede permissão de administrador."""
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(onde), str(alvo)], check=True, capture_output=True)
    else:
        onde.symlink_to(alvo, target_is_directory=True)


def amendment_cases(base: Path) -> list[tuple[str, bool, str]]:
    """25/12: a Luz e o caderno de emendas contam juntos contra `luz_max` (20 palavras aqui), e as três conferências do caderno."""
    resultados = []
    (base / "emendas").mkdir()
    raiz = produto_de_mentira(base / "emendas")
    conferencia = carregar_a_conferencia()
    caderno = raiz / ".delta-11/luz/emendas"

    def write_amendment(nome: str, situacao: str | None = "aberta", trecho: str = "", sim: str | None = "2026-12-25 10:30", camada: int | str = 7,
                        texto: str = "exportar o relatório em planilha para o contador", entrou: str = "") -> None:
        """`None` tira a linha do arquivo; vazio a deixa sem valor."""
        linhas = ["Data: 2026-12-25", f"{'Troca' if trecho else 'Acrescenta'}: {texto}", *([f"Trecho da Luz trocado: {trecho}"] if trecho else []),
                  *([f"Sim do dono: {sim}"] if sim is not None else []), *([f"Situação: {situacao}"] if situacao is not None else []),
                  f"Camada mais baixa atingida: {camada}", *([f"Entrou na Luz: {entrou}"] if entrou else [])]
        escrever(raiz, f".delta-11/luz/emendas/2026-12-25-{nome}.md", "\n".join(linhas) + "\n")

    def clear_notebook() -> None:
        shutil.rmtree(caderno, ignore_errors=True)

    def light_lines(quadro: str = "camada-2") -> str:
        """O que a conferência diz da Luz e das emendas num quadro. O que não existe é criado só para a pergunta. O de uma equipe e o de duas
        camadas juntas o programa não confere sozinho: a pergunta vai direto às duas funções das emendas."""
        pasta = raiz / ".delta-11/quadro" / quadro
        criado = not pasta.exists()
        if criado:
            escrever(raiz, f".delta-11/quadro/{quadro}/abertura.md", "# Abertura\n")
        if re.match(r"funcionalidade-|camada-[1-7]-[1-7]", quadro):
            linhas = [*conferencia.conferir_tamanhos_e_sem_depois(raiz, pasta, raiz / f".delta-11/estado/{quadro}.md"), *conferencia.check_amendments(raiz)]
        else:
            linhas = conferencia.conferir(raiz, quadro)
        if criado:
            shutil.rmtree(pasta)
        return "\n".join(l for l in linhas if re.search(r": a Luz (?:com|ainda)|emenda", l))

    def check(nome: str, certo: bool, texto: str) -> None:
        resultados.append((f"emendas da Luz: {nome}", certo, texto))

    texto = light_lines()
    check("sem caderno, a conta é só a da Luz, e nada mais é dito", texto == "OK: a Luz com 3 palavras (limite `luz_max`: 20).", texto)
    write_amendment("aberta")
    texto = light_lines()
    check("emenda aberta não entra na conta", texto == "OK: a Luz com 3 palavras (limite `luz_max`: 20).", texto)
    write_amendment("aberta", situacao="feita")
    quantas = conferencia.palavras((caderno / "2026-12-25-aberta.md").read_text(encoding="utf-8"))
    texto = light_lines()
    check("emenda feita soma na conta; fora da Camada 1, passar do limite só INFORMA",
         f"INFORMA: a Luz com {3 + quantas} palavras, contada 1 emenda feita (limite `luz_max`: 20)" in texto and "FALTA" not in texto and quantas + 3 > 20, texto)
    escrever(raiz, ".delta-11/quadro/camada-1-r1/abertura.md", "# Abertura\n")
    for quadro in ("camada-1", "camada-1-r1"):
        texto = light_lines(quadro)
        check(f"passar do limite no quadro `{quadro}` é FALTA", f"FALTA: a Luz com {3 + quantas} palavras" in texto, texto)
    shutil.rmtree(raiz / ".delta-11/quadro/camada-1-r1")
    for trecho, como in (("uma Luz curta", "troca trecho da Luz"), ("", "só acrescenta")):
        write_amendment("que-atinge", trecho=trecho, camada=5)
        for quadro, resposta in (("camada-5", "FALTA"), ("camada-5-r1", "FALTA"), ("camada-1", "FALTA"), ("camada-4", "INFORMA"),
                                 ("funcionalidade-relatorios", "INFORMA"), ("pedido-exportar", "INFORMA")):
            texto = light_lines(quadro)
            check(f"com emenda aberta que {como} e atinge a Camada 5, passar do limite no quadro `{quadro}` é {resposta}",
                  f"{resposta}: a Luz com {3 + quantas} palavras, contada 1 emenda feita" in texto, texto)
    write_amendment("que-atinge", sim="", camada=5)
    texto = light_lines("camada-5")
    check("emenda à espera do sim não faz o limite cobrar na camada que ela atinge", f"INFORMA: a Luz com {3 + quantas} palavras" in texto and "FALTA" not in texto, texto)
    write_amendment("que-atinge", situacao="feita", trecho="uma Luz curta")
    texto = light_lines()
    check("a emenda feita que trocou o trecho não soma: o texto dela já está na Luz", "contada 1 emenda feita (" in texto and "FALTA" not in texto, texto)
    clear_notebook()
    for nome, situacao, entrou, soma in (("a feita que já entrou na Luz não soma", "feita", "2026-12-25", False),
                                         ("a feita com uma data que não existe em `Entrou na Luz:` continua somando", "feita", "2026-02-31", True),
                                         ("a feita com o molde em `Entrou na Luz:` continua somando", "feita", "<AAAA-MM-DD>", True),
                                         ("a substituída não soma", "substituída", "", False), ("a recusada não soma", "recusada", "", False)):
        write_amendment("conta", situacao=situacao, entrou=entrou)
        texto = light_lines()
        check(nome, ("contada 1 emenda feita" in texto) if soma else texto == "OK: a Luz com 3 palavras (limite `luz_max`: 20).", texto)
    clear_notebook()

    without_text = "FALTA: emenda sem o texto novo na própria linha do `Acrescenta:` ou do `Troca:`: 2026-12-25-sem-texto.md"
    for nome, novo in (("vazio", ""), ("ainda no molde", "<o critério novo>"), ("só na linha de baixo", "\nexportar em planilha"),
                       ("com `nenhum`", "nenhum"), ("com `Não.`", "Não.")):
        for situacao, sim, acusa in (("feita", "2026-12-25 10:30", True), ("aberta", "2026-12-25 10:30", True), ("aberta", "", False),
                                     ("substituída", "2026-12-25 10:30", False), ("recusada", "", False)):
            for trecho in ("", "uma Luz curta"):
                write_amendment("sem-texto", situacao=situacao, sim=sim, trecho=trecho, texto=novo)
                texto = light_lines()
                check(f"a emenda {situacao}{'' if sim else ' sem o sim'} com o `{'Troca' if trecho else 'Acrescenta'}:` {nome} {'é FALTA e' if acusa else 'não é acusada e'} não soma",
                      (without_text in texto) == acusa and texto.count("FALTA") == int(acusa) and "OK: a Luz com 3 palavras (" in texto, texto)
    escrever(raiz, ".delta-11/luz/emendas/2026-12-25-sem-texto.md",
             "exportar em planilha\nSim do dono: 2026-12-25 10:30\nSituação: feita\nCamada mais baixa atingida: 7\n")
    texto = light_lines()
    check("a emenda feita sem `Acrescenta:` nem `Troca:` é FALTA", without_text in texto, texto)
    clear_notebook()

    # os campos do texto que se contradizem: com o sim, ou já feita, é FALTA; antes do sim é rascunho, e só avisa
    old_excerpt, both, wrong_field, no_excerpt = "Trecho da Luz trocado: uma Luz curta", "emenda com `Acrescenta:` e `Troca:` preenchidos juntos", \
        "emenda com `Trecho da Luz trocado:` e o texto novo no `Acrescenta:`", "emenda com `Troca:` e sem `Trecho da Luz trocado:`"
    for nome, texto_da_emenda, erro, ordem in (
            ("os dois textos juntos", "exportar\nTroca: exportar em papel", both, "deixe só um dos dois"),
            ("os dois textos juntos e o trecho trocado", f"exportar\nTroca: exportar em papel\n{old_excerpt}", both, "deixe só um dos dois"),
            ("o trecho trocado e só o `Acrescenta:`", f"exportar\n{old_excerpt}", wrong_field, "passe o texto para o `Troca:`"),
            ("o `Troca:` sem a linha do trecho", "\nTroca: exportar em papel", no_excerpt, "copie da Luz o trecho velho"),
            ("o `Troca:` e o trecho vazio", "\nTroca: exportar em papel\nTrecho da Luz trocado:", no_excerpt, "copie da Luz o trecho velho"),
            ("o `Troca: retirado` sem o trecho", "\nTroca: retirado", no_excerpt, "copie da Luz o trecho velho")):
        for situacao, sim, resposta in (("feita", "2026-12-25 10:30", "FALTA"), ("aberta", "2026-12-25 10:30", "FALTA"), ("aberta", "", "INFORMA"),
                                        ("substituída", "2026-12-25 10:30", ""), ("recusada", "", "")):
            write_amendment("torta", situacao=situacao, sim=sim, texto=texto_da_emenda)
            linhas = light_lines().splitlines()
            acusam = [linha for linha in linhas if erro in linha and "2026-12-25-torta.md" in linha and ordem in linha]
            check(f"a emenda {situacao}{'' if sim else ' sem o sim'} com {nome}: {resposta or 'nada'}",
                  [linha.split(":")[0] for linha in acusam] == ([resposta] if resposta else []) and sum(linha.startswith("FALTA") for linha in linhas) == (resposta == "FALTA"), str(linhas))
    write_amendment("os-dois", situacao="feita", texto="exportar em planilha\nTroca: nenhum\nTrecho da Luz trocado: não")
    texto = light_lines()
    check("a feita com `Acrescenta:` e `Troca: nenhum` só acrescenta: soma e não é acusada", "contada 1 emenda feita" in texto and "FALTA" not in texto, texto)
    clear_notebook()

    for nome, sim in (("sem a linha", None), ("com o molde sem preencher", "<AAAA-MM-DD HH:MM>"), ("só com a palavra", "sim"), ("com uma data que não existe", "2026-13-01 10:30"), ("com uma data futura", "2099-01-01 10:30")):
        write_amendment("sem-sim", sim=sim)
        texto = light_lines()
        check(f"o sim do dono {nome} é FALTA, com o nome da emenda", "FALTA: emenda sem `Sim do dono: <AAAA-MM-DD HH:MM>`" in texto and "2026-12-25-sem-sim.md" in texto, texto)
    check("a mensagem do sim pede o trecho novo, e o velho só na troca", "Mostre ao dono o trecho novo (e o velho, na troca) e espere a resposta" in texto, texto)
    write_amendment("sem-sim", situacao="feita", sim="")
    texto = light_lines()
    check("a emenda feita com o sim do dono vazio é FALTA", "FALTA: emenda sem `Sim do dono: <AAAA-MM-DD HH:MM>`" in texto and "espera do sim" not in texto, texto)
    write_amendment("sem-sim", sim="", camada="")
    for quadro in ("camada-2", "funcionalidade-relatorios"):
        texto = light_lines(quadro)
        check(f"no quadro `{quadro}`, a emenda aberta à espera do sim do dono só INFORMA, e a camada vazia não é acusada",
              "INFORMA: emenda à espera do sim do dono: 2026-12-25-sem-sim.md" in texto and "FALTA" not in texto, texto)
    for situacao in ("substituída", "recusada"):
        for sim in ("", None):
            write_amendment("sem-sim", situacao=situacao, sim=sim, camada="", trecho="uma Luz curta")
            texto = light_lines()
            check(f"a emenda {situacao} {'com o sim vazio' if sim == '' else 'sem a linha do sim'} e sem camada não é acusada de nada",
                  texto == "OK: a Luz com 3 palavras (limite `luz_max`: 20).", texto)
    clear_notebook()

    for situacao in ("aberta", "feita"):
        for camada in ("", "<N>", "0", "8", "12"):
            write_amendment("sem-camada", situacao=situacao, camada=camada)
            for quadro in ("camada-2", "funcionalidade-relatorios"):
                texto = light_lines(quadro)
                check(f"no quadro `{quadro}`, a emenda {situacao} com o sim e com `Camada mais baixa atingida: {camada}` é FALTA",
                      "FALTA: emenda sem `Camada mais baixa atingida:` de 1 a 7: 2026-12-25-sem-camada.md" in texto
                      and "o CRONOS (no grande, o ARQUITETO) diz a camada, e o ATLAS a grava" in texto, texto)
    clear_notebook()
    for nome, situacao in (("ausente", None), ("vazia", ""), ("no molde", "<aberta>"), ("com outra palavra", "pronta"), ("com dois valores", "aberta\nSituação: feita")):
        write_amendment("sem-situacao", situacao=situacao)
        for quadro in ("camada-2", "funcionalidade-relatorios"):
            texto = light_lines(quadro)
            check(f"no quadro `{quadro}`, a emenda com a `Situação:` {nome} é FALTA e não soma",
                  "FALTA: emenda sem `Situação:` válida (`aberta`, `feita`, `substituída` ou `recusada`): 2026-12-25-sem-situacao.md" in texto
                  and "OK: a Luz com 3 palavras (" in texto, texto)
    clear_notebook()

    not_an_amendment = "FALTA: arquivo do caderno que não vale como emenda"
    write_amendment("base", situacao="feita")
    valida = (caderno / "2026-12-25-base.md").read_text(encoding="utf-8")
    clear_notebook()
    for nome in ("rascunho.md", "2026-12-25.md", "2026-12-25-exportar.MD", "2026-12-25-exportar.txt", "2026-12-25-exportar", "antigas/2026-12-25-exportar.md"):
        escrever(raiz, f".delta-11/luz/emendas/{nome}", valida)
        for quadro in ("camada-2", "funcionalidade-relatorios"):
            texto = light_lines(quadro)
            check(f"no quadro `{quadro}`, o arquivo do caderno com o nome `{nome}` é FALTA e não soma",
                  not_an_amendment in texto and nome.split("/")[0] in texto and "OK: a Luz com 3 palavras (" in texto and texto.count("FALTA") == 1, texto)
        clear_notebook()
    for nome in (".DS_Store", "Thumbs.db", "desktop.ini"):
        escrever(raiz, f".delta-11/luz/emendas/{nome}", "do sistema\n")
    texto = light_lines()
    check("os arquivos que o sistema do computador cria na pasta não são acusados", texto == "OK: a Luz com 3 palavras (limite `luz_max`: 20).", texto)
    clear_notebook()
    (caderno / "2026-12-25-pasta.md").mkdir(parents=True)
    texto = light_lines()
    check("uma pasta com nome de emenda é FALTA e não derruba a conferência", not_an_amendment in texto and "2026-12-25-pasta.md" in texto, texto)
    clear_notebook()
    if os.name != "nt":  # no Windows, criar a ligação pede permissão de administrador
        escrever(raiz, "fora-do-caderno.md", valida)
        caderno.mkdir(parents=True)
        (caderno / "2026-12-25-ligada.md").symlink_to(raiz / "fora-do-caderno.md")
        texto = light_lines()
        check("uma ligação simbólica no caderno é FALTA e não soma", not_an_amendment in texto and "OK: a Luz com 3 palavras (" in texto, texto)
        clear_notebook()
        (raiz / "fora-do-caderno.md").unlink()
    luz = caderno.parent
    for pasta in (caderno, luz):
        shutil.rmtree(luz, ignore_errors=True)
        escrever(raiz, "de-fora/2026-12-25-ligada.md" if pasta == caderno else "de-fora/emendas/2026-12-25-ligada.md", valida)
        pasta.parent.mkdir(parents=True, exist_ok=True)
        link_folder(raiz / "de-fora", pasta)
        texto = light_lines()
        check(f"a pasta `{pasta.name}` que é {'junção' if os.name == 'nt' else 'ligação simbólica'} é FALTA, e nada dela soma",
              not_an_amendment in texto and f": {pasta.name}." in texto and "OK: a Luz com 3 palavras (" in texto, texto)
        pasta.unlink()  # no Windows, tira a junção e deixa a pasta de fora
        shutil.rmtree(raiz / "de-fora")

        # a junção imitada, em qualquer sistema: a pasta comum que o disco diz ter a marca de junção (o `is_symlink` não a vê)
        for trecho in ("", "uma Luz curta"):
            write_amendment("na-juncao", situacao="aberta" if trecho else "feita", trecho=trecho)
            de_verdade = os.lstat

            def de_mentira(caminho, *args, **kwargs):
                if Path(caminho) == pasta:
                    return SimpleNamespace(st_mode=stat.S_IFDIR | 0o755, st_reparse_tag=0xA0000003)
                return de_verdade(caminho, *args, **kwargs)

            os.lstat = de_mentira
            try:
                texto = light_lines()
                lidas = conferencia.light_amendments(raiz)
            finally:
                os.lstat = de_verdade
            if trecho:
                check(f"a pasta `{pasta.name}` que é junção (imitada) não dá à trava emenda que abra a Luz",
                      [e["name"] for e in lidas] == [pasta.name] and not any(e["is_amendment"] or e["open"] or e["approved"] for e in lidas), str(lidas))
            else:
                check(f"a pasta `{pasta.name}` que é junção (imitada) é FALTA, e nada dela soma",
                      not_an_amendment in texto and f": {pasta.name}." in texto and "OK: a Luz com 3 palavras (" in texto, texto)
            clear_notebook()
        # o que não se consegue olhar, a ligação quebrada, o arquivo no lugar da pasta e a pasta que não abre
        def does_not_count(como: str) -> None:
            texto, lidas = light_lines(), conferencia.light_amendments(raiz)
            check(f"a pasta `{pasta.name}` {como} é FALTA, e nada dela vale",
                  not_an_amendment in texto and f": {pasta.name}." in texto and "OK: a Luz com 3 palavras (" in texto and not any(e["is_amendment"] for e in lidas), texto)

        def sem_olhar(caminho, *args, **kwargs):
            if Path(caminho) == pasta:
                raise PermissionError(13, "imitado")
            return de_verdade(caminho, *args, **kwargs)

        write_amendment("sem-olhar", situacao="feita")
        os.lstat = sem_olhar
        try:
            does_not_count("que não se consegue olhar (imitado)")
        finally:
            os.lstat = de_verdade
        if os.name != "nt" and os.geteuid() != 0:  # no Windows o `chmod` não fecha a leitura, e o administrador lê tudo
            pasta.chmod(0)
            try:
                does_not_count("que não abre")
            finally:
                pasta.chmod(0o755)
        shutil.rmtree(luz)
        pasta.parent.mkdir(parents=True, exist_ok=True)
        pasta.write_text(valida, encoding="utf-8")
        does_not_count("que é um arquivo comum")
        pasta.unlink()
        (raiz / "alvo-que-some").mkdir()
        link_folder(raiz / "alvo-que-some", pasta)
        (raiz / "alvo-que-some").rmdir()
        does_not_count("que é uma ligação quebrada")
        pasta.unlink()
    for cerca, outra in (("```", "~~~"), ("~~~", "```")):
        for dentro in ("", outra + "\n"):  # a outra marca, dentro do bloco, não o fecha
            como = f"`{cerca}`" + (f" com `{outra}` dentro" if dentro else "")
            escrever(raiz, ".delta-11/luz/emendas/2026-12-25-exemplo.md", f"{cerca}\n{dentro}{valida}{cerca}\n")
            texto = light_lines()
            check(f"a emenda com os campos dentro de um bloco de código {como} é FALTA e não soma",
                  "FALTA: emenda sem `Situação:` válida" in texto and "fora de bloco de código" in texto and "OK: a Luz com 3 palavras (" in texto, texto)
            escrever(raiz, ".delta-11/luz/emendas/2026-12-25-exemplo.md", f"{valida}{cerca}\n{dentro}Situação: aberta\n{cerca}\n")
            texto = light_lines()
            check(f"um exemplo em bloco de código {como} não contradiz os campos da emenda", "contada 1 emenda feita" in texto and "FALTA" not in texto, texto)
    clear_notebook()

    not_in_light = "INFORMA: emenda com um `Trecho da Luz trocado:` que não está na Luz: 2026-12-25-trecho.md"
    for nome, trecho, situacao, sim, avisa in (("que está na Luz", "uma Luz curta", "aberta", "2026-12-25 10:30", False),
                                               ("entre aspas e com outro espaço", '"uma  Luz curta"', "aberta", "2026-12-25 10:30", False),
                                               ("que a Luz não tem", "outra frase", "aberta", "2026-12-25 10:30", True),
                                               ("que a Luz não tem, à espera do sim,", "outra frase", "aberta", "", False),
                                               ("que a Luz não tem mais, na emenda feita,", "outra frase", "feita", "2026-12-25 10:30", False)):
        write_amendment("trecho", trecho=trecho, situacao=situacao, sim=sim)
        texto = light_lines()
        check(f"o trecho trocado {nome} {'só INFORMA' if avisa else 'não é avisado'}", (not_in_light in texto) == avisa and "FALTA" not in texto, texto)
    write_amendment("trecho", trecho="a frase velha", texto="uma Luz curta")
    texto = light_lines()
    check("o trecho trocado que a Luz não tem mais, com o texto novo já na Luz, não é avisado", not_in_light not in texto and "FALTA" not in texto, texto)
    for novo, avisa in (("retirado", False), ("Retirado.", False), ("`retirado`", False), ("retirado o limite de três projetos", True), ("o trecho retirado", True)):
        write_amendment("trecho", trecho="a frase velha", texto=novo)
        texto = light_lines()
        check(f"com o trecho já fora da Luz, `Troca: {novo}` {'continua avisado' if avisa else 'não é avisado'}",
              (not_in_light in texto) == avisa and "FALTA" not in texto, texto)
    clear_notebook()

    write_amendment("na-camada-2", camada=2)
    texto = light_lines()
    check("emenda aberta de uma camada ainda aberta não é acusada", "FALTA" not in texto, texto)
    escrever(raiz, ".delta-11/quadro/camada-2/selo.md", "SELADO\n")
    texto = light_lines("camada-1")
    check("emenda aberta de uma camada já selada, sem quadro aberto para ela, é FALTA",
         "FALTA: emenda aberta de camada já selada, sem quadro aberto para ela" in texto and "2026-12-25-na-camada-2.md (Camada 2)" in texto, texto)
    check("a acusação diz primeiro que a troca só de palavras não reabre camada",
          "se só troca palavras, nada reabre: o ATLAS troca a Luz e a marca `Situação: feita`" in texto and texto.find("se só troca palavras") < texto.find("o CRONOS reabre"), texto)
    write_amendment("na-camada-2", sim="", camada=2)
    texto = light_lines("camada-1")
    check("a emenda à espera do sim, de uma camada já selada, não é acusada", "INFORMA: emenda à espera do sim do dono" in texto and "FALTA" not in texto, texto)
    write_amendment("na-camada-2", camada=2)
    escrever(raiz, ".delta-11/quadro/camada-2-r1/abertura.md", "# Abertura\n")
    texto = light_lines("camada-1")
    check("com a camada reaberta, a emenda aberta tem quadro e não é acusada", "FALTA" not in texto, texto)
    escrever(raiz, ".delta-11/quadro/camada-2-r1/selo.md", "SELADO\n")
    texto = light_lines("camada-1")
    check("com a reaberta também selada, a emenda que continua aberta volta a ser FALTA", "2026-12-25-na-camada-2.md (Camada 2)" in texto, texto)
    write_amendment("na-camada-2", situacao="feita", camada=2)
    texto = light_lines("camada-1")
    check("a emenda feita de uma camada selada não é acusada", "emenda aberta" not in texto and "na-camada-2" not in texto, texto)
    write_amendment("na-camada-2", camada=2)
    escrever(raiz, ".delta-11/quadro/camada-2-r2/abertura.md", "# Abertura\n")
    escrever(raiz, ".delta-11/quadro/camada-2-r2/quadro.md", "Situação: parada\n")
    texto = light_lines("camada-1")
    check("um quadro parado não conta como aberto para a emenda", "2026-12-25-na-camada-2.md (Camada 2)" in texto, texto)
    clear_notebook()
    escrever(raiz, ".delta-11/quadro/camada-5/abertura.md", "# Abertura\n")
    escrever(raiz, ".delta-11/quadro/camada-5/selo.md", "SELADO\n")
    write_amendment("funcionalidade-nova", camada=5)
    texto = light_lines("camada-1")
    check("funcionalidade nova com a Camada 5 selada é FALTA enquanto o CRONOS não a reabre", "2026-12-25-funcionalidade-nova.md (Camada 5)" in texto, texto)
    escrever(raiz, ".delta-11/quadro/camada-5-r1/abertura.md", "# Abertura\n")
    texto = light_lines("camada-1")
    check("com `camada-5-r1` aberta, a funcionalidade nova não é acusada", "FALTA" not in texto, texto)
    clear_notebook()

    escrever(raiz, ".delta-11/luz.md", "uma Luz curta\nPedido novo: exportar\nPedido novo: imprimir\n")
    texto = light_lines()
    check("`Pedido novo:` antigo na Luz, sem emenda, continua valendo e não é acusado", "Pedido novo" not in texto, texto)
    write_amendment("so-acrescenta")
    texto = light_lines()
    check("`Pedido novo:` antigo com emenda que só acrescenta também não é acusado", "Pedido novo" not in texto, texto)
    write_amendment("que-ajusta", trecho="uma Luz curta")
    texto = light_lines()
    check("`Pedido novo:` antigo com emenda aberta que ajusta a Luz é FALTA", "FALTA: a Luz ainda tem 2 linha(s) `Pedido novo:`" in texto, texto)
    write_amendment("que-ajusta", situacao="feita", trecho="uma Luz curta")
    texto = light_lines()
    check("`Pedido novo:` antigo com a emenda que ajustou a Luz já feita só INFORMA (a Luz fechou de novo)",
         "INFORMA: a Luz ainda tem 2 linha(s) `Pedido novo:`" in texto and "FALTA" not in texto, texto)
    for nome, situacao, sim in (("à espera do sim", "aberta", ""), ("substituída", "substituída", "2026-12-25 10:30"), ("recusada", "recusada", "")):
        write_amendment("que-ajusta", situacao=situacao, sim=sim, trecho="uma Luz curta")
        texto = light_lines()
        check(f"`Pedido novo:` antigo com a emenda que ajustaria a Luz {nome} não é acusado nem avisado", "Pedido novo" not in texto, texto)
    clear_notebook()
    escrever(raiz, ".delta-11/luz/emendas", "um arquivo no lugar da pasta\n")
    texto = light_lines()
    check("um arquivo no lugar da pasta das emendas não derruba a conferência", "OK: a Luz com" in texto, texto)
    return resultados


def casos_das_equipes(base: Path) -> list[tuple[str, bool, str]]:
    """24/12: o selo da Camada 5 (ou da reaberta) espera todas as equipes de funcionalidade fecharem o próprio quadro."""
    resultados = []
    (base / "equipes").mkdir()
    raiz = produto_de_mentira(base / "equipes")
    quadros = raiz / ".delta-11/quadro"

    def equipe(nome: str, situacao: str | None = "aberto", abertura: bool = True) -> None:
        if abertura:
            escrever(raiz, f".delta-11/quadro/{nome}/abertura.md", "# Abertura\n")
        if situacao is not None:
            escrever(raiz, f".delta-11/quadro/{nome}/quadro.md", f"# Quadro\n\nSituação: {situacao}\n")

    def diz(quadro: str = "camada-5") -> str:
        return "\n".join(conferencia.conferir_as_equipes(raiz, quadro))

    resultados.append(("sem quadro de equipe nenhum, a conferência das equipes não diz nada", diz() == "", diz()))
    equipe("funcionalidade-pagamentos")
    equipe("funcionalidade-loja", situacao=None)  # só a abertura escrita: já está aberta
    texto = diz()
    resultados.append(("duas equipes abertas (uma só com a abertura escrita): FALTA, com a conta e os nomes",
                       texto.startswith("FALTA: 2 equipe(s) de funcionalidade ainda aberta(s): funcionalidade-loja, funcionalidade-pagamentos.")
                       and "`situação: feita`" in texto, texto))
    for quadro, espera in (("camada-3", False), ("camada-4", False), ("camada-6", False), ("camada-6-7", False), ("camada-5-r2", True),
                           ("camada-4-5-r1", False), ("camada-2-6", False), ("camada-5-6-r3", False), ("funcionalidade-loja", False), ("../camada-5", False)):
        texto = diz(quadro)
        resultados.append((f"com equipe aberta, o quadro {quadro} {'espera as equipes' if espera else 'não é cobrado por elas'}",
                           texto.startswith("FALTA: 2 equipe(s)") if espera else texto == "", texto))
    equipe("funcionalidade-loja", situacao="feita")
    texto = diz()
    resultados.append(("uma equipe fechou e a outra não: FALTA só com a que falta",
                       texto.startswith("FALTA: 1 equipe(s) de funcionalidade ainda aberta(s): funcionalidade-pagamentos.") and "loja" not in texto, texto))
    equipe("funcionalidade-pagamentos", situacao="**Feita** em 24/12")
    equipe("funcionalidade-busca", situacao="selado")
    equipe("funcionalidade-avisos", situacao="encerrada")
    equipe("funcionalidade-relatorios", situacao="parada")
    texto = diz()
    resultados.append(("todas fecharam (feita, selado, encerrada, parada): OK, com a conta", texto == "OK: as 5 equipe(s) de funcionalidade fecharam.", texto))
    equipe("funcionalidade-relatorios", situacao="em andamento, não parada nem feita")
    texto = diz()
    resultados.append(("a palavra de fechamento no meio da situação não fecha a equipe: vale como a situação começa",
                       texto.startswith("FALTA: 1 equipe(s)") and "relatorios" in texto, texto))
    equipe("funcionalidade-relatorios", situacao="feita")

    equipe("funcionalidade-Maiuscula")  # nome novo, sem irmã em minúsculas: igual no Mac, no Windows e no Linux
    equipe("funcionalidade--dupla")
    equipe("funcionalidade-")
    equipe("funcionalidades")
    equipe("funcionalidade-com_sublinhado")
    (quadros / "funcionalidade-vazia").mkdir()
    texto = diz()
    resultados.append(("pasta com nome fora do formato e pasta de equipe vazia (que nunca abriu) não entram na conta",
                       texto == "OK: as 5 equipe(s) de funcionalidade fecharam.", texto))
    (quadros / "funcionalidade-busca" / "abertura.md").unlink(); (quadros / "funcionalidade-busca" / "quadro.md").unlink()
    texto = diz()
    resultados.append(("a conta do OK só leva equipe que chegou a abrir", texto == "OK: as 4 equipe(s) de funcionalidade fecharam.", texto))
    equipe("funcionalidade-busca", situacao="selado")
    try:
        (quadros / "funcionalidade-atalho").symlink_to(quadros / "camada-2", target_is_directory=True)
        texto = diz()
        resultados.append(("atalho (link) com nome de quadro de equipe não é seguido", "atalho" not in texto and texto.startswith("OK: as 5 equipe(s)"), texto))
        (quadros / "funcionalidade-atalho").unlink()
    except OSError:
        resultados.append(("atalho (link) com nome de quadro de equipe não é seguido (PULADO: este sistema não deixou criar o atalho)", True, ""))

    for n in range(10):
        equipe(f"funcionalidade-extra-{n}")
    texto = diz()
    resultados.append(("mais de oito abertas: a conta é inteira e a lista mostra oito nomes",
                       texto.startswith("FALTA: 10 equipe(s)") and texto.count("funcionalidade-extra-") == 8, texto))
    for n in range(10):
        equipe(f"funcionalidade-extra-{n}", situacao="feita")

    escrever(raiz, ".delta-11/quadro/camada-5/abertura.md", "# Abertura\n\nAberta: 2026-12-24 10:00. Tamanho: pequeno.\n")
    equipe("funcionalidade-pagamentos", situacao="aberto")
    codigo, texto = rodar_a_conferencia(raiz, "camada-5")
    resultados.append(("de ponta a ponta: a conferência da Camada 5 sai com FALTA e código 1 enquanto uma equipe está aberta",
                       codigo == 1 and "FALTA: 1 equipe(s) de funcionalidade ainda aberta(s): funcionalidade-pagamentos." in texto, texto[-600:]))
    equipe("funcionalidade-pagamentos", situacao="feita")
    codigo, texto = rodar_a_conferencia(raiz, "camada-5")
    resultados.append(("de ponta a ponta: com as equipes fechadas, a conferência da Camada 5 diz OK para elas",
                       "OK: as 15 equipe(s) de funcionalidade fecharam." in texto and "equipe(s) de funcionalidade ainda aberta(s)" not in texto, texto[-600:]))
    resultados.append(("de ponta a ponta: o código de saída da conferência da Camada 5 combina com o que ela escreveu (1 com FALTA, 0 sem)",
                       codigo == int(any(l.startswith("FALTA") for l in texto.splitlines())), f"código {codigo}: {texto[-600:]}"))
    codigo, texto = rodar_a_conferencia(raiz, "camada-2")
    resultados.append(("de ponta a ponta: a conferência de outra camada não fala das equipes", "equipe(s) de funcionalidade" not in texto, texto[-600:]))
    resultados.append(("de ponta a ponta: o código de saída da conferência da Camada 2 combina com o que ela escreveu",
                       codigo == int(any(l.startswith("FALTA") for l in texto.splitlines())), f"código {codigo}: {texto[-600:]}"))
    return resultados


def carregar_a_conferencia():
    especificacao = importlib.util.spec_from_file_location("conferencia_do_pulso", MOTOR / "ganchos" / "conferencia.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def carregar_a_caixa():
    especificacao = importlib.util.spec_from_file_location("caixa_do_produto", MOTOR / "ganchos" / "caixa-do-produto.py")
    modulo = importlib.util.module_from_spec(especificacao)
    sys.path.insert(0, str(MOTOR / "ganchos"))
    especificacao.loader.exec_module(modulo)
    return modulo


def titulo_do_bloco(bloco: str) -> str:
    primeira = bloco.lstrip().splitlines()[0] if bloco.strip() else ""
    achado = re.match(r"\*\*([^*]+)\*\*", primeira.strip())
    return achado.group(1) if achado else ""


def casos_do_recorte(base: Path) -> list[tuple[str, bool, str]]:
    caixa = carregar_a_caixa()
    raiz = base / "produto-do-recorte"
    escrever(raiz, ".delta-11/motor/modelos/testes-do-fruto.md", MODELO_DO_FRUTO.read_text(encoding="utf-8"))
    blocos = re.split(r"\n\s*\n", MODELO_DO_FRUTO.read_text(encoding="utf-8"))
    de_toda_camada = [b.strip() for b in blocos if b.strip() and not b.startswith(("# ", "| Camada")) and "Camada" not in titulo_do_bloco(b)]
    resultados = []
    for camada in "1234567":
        recorte = caixa.recorte_do_fruto(raiz, camada)
        linhas_da_tabela = [l for l in recorte.splitlines() if re.match(r"\| \d\.", l)]
        so_a_dela = len(linhas_da_tabela) == 1 and linhas_da_tabela[0].startswith(f"| {camada}.")
        todas_as_gerais = all(b in recorte for b in de_toda_camada)
        lista_fechada = "O que bloqueia o selo, em toda camada (a lista fechada)" in recorte
        titulos = [titulo_do_bloco(b) for b in blocos if "Camada" in titulo_do_bloco(b)]
        de_outras = [t for t in titulos if camada not in re.findall(r"\d", t) and t in recorte]
        das_dela = [t for t in titulos if camada in re.findall(r"\d", t) and t not in recorte]
        certo = so_a_dela and todas_as_gerais and lista_fechada and not de_outras and not das_dela
        palavras = len(recorte.split())
        resultados.append((f"`olhar fruto {camada}`: a linha da Camada {camada}, os parágrafos de toda camada, a lista fechada e só os dela ({palavras} palavras)",
                           certo, f"outras: {de_outras}; faltaram: {das_dela}; linhas: {linhas_da_tabela}"))
    inteiro = len(MODELO_DO_FRUTO.read_text(encoding="utf-8").split())
    maior = max(len(caixa.recorte_do_fruto(raiz, c).split()) for c in "1234567")
    resultados.append((f"todo recorte é menor que o modelo inteiro ({maior} contra {inteiro} palavras)", maior < inteiro, ""))
    return resultados



def casos_do_selo_das_copias(base: Path) -> list[tuple[str, bool, str]]:
    """23/12: a Camada 3 só sela com a rodada das candidatas fechada. A conferência pergunta à esteira (que só olha) o que ainda há de cópia e de
    trabalho guardado: trabalho que não entrou é FALTA; pasta sem trabalho é INFORMA; nas outras camadas a pergunta não é feita."""
    resultados = []
    copias = ".claude/worktrees"

    def das_copias(raiz: Path) -> str:
        return "\n".join(conferencia.conferir_as_copias(raiz))

    def produto_instalado(nome: str) -> Path:
        """A esteira só roda com a gaveta do sistema e a procura de segredos ao lado dos ganchos, como o instalador deixa em todo produto."""
        raiz = produto_com_tela(base, nome)
        ganchos = raiz / ".claude/hooks/delta-11"
        shutil.copytree(MOTOR / "sistemas", ganchos / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))
        for peca in ("segredos.py", "carimbo.py"):
            shutil.copy2(MOTOR / "ganchos" / peca, ganchos / peca)
        shutil.copy2(MOTOR / "agentes" / "lugares.json", ganchos / "lugares.json")
        return raiz

    sem_gaveta = das_copias(produto_com_tela(base, "selo-sem-a-gaveta"))
    resultados.append(("23/12 o selo da Camada 3 num produto com o motor pela metade: FALTA com o motivo que a esteira deu (nunca um OK calado)",
                       "FALTA: a conferência das cópias de candidata não terminou" in sem_gaveta and "gaveta do sistema" in sem_gaveta, sem_gaveta))

    raiz = produto_instalado("selo-sem-copia")
    saida = das_copias(raiz)
    resultados.append(("23/12 o selo da Camada 3 sem cópia nenhuma: OK, sem FALTA",
                       "OK: nenhuma cópia de candidata aberta e nenhum trabalho guardado sem entregar." in saida and sem_falta(saida), saida))

    raiz = produto_instalado("selo-com-trabalho")
    git(raiz, "worktree", "add", "-q", "--detach", f"{copias}/c1", "HEAD")
    escrever(raiz / copias / "c1", "src/telas/nova.js", "trabalho que não entrou\n")
    saida = das_copias(raiz)
    resultados.append(("23/12 o selo da Camada 3 com trabalho numa cópia de candidata: FALTA, com o nome da cópia e os dois comandos do CRONOS",
                       f"FALTA: a cópia de candidata {copias}/c1 tem trabalho que não entrou" in saida and f"--copia {copias}/c1" in saida
                       and f"--descartar {copias}/c1" in saida, saida))
    _, inteira = rodar_a_conferencia(raiz, "camada-3")
    _, da_segunda = rodar_a_conferencia(raiz, "camada-2")
    resultados.append(("23/12 a conferência inteira da Camada 3 leva a FALTA da cópia; a da Camada 2 não pergunta pelas cópias",
                       f"FALTA: a cópia de candidata {copias}/c1 tem trabalho que não entrou" in inteira and "cópia de candidata" not in da_segunda,
                       inteira + da_segunda))

    raiz = produto_instalado("selo-pasta-sem-trabalho")
    git(raiz, "worktree", "add", "-q", "--detach", f"{copias}/c2", "HEAD")
    saida = das_copias(raiz)
    resultados.append(("23/12 o selo da Camada 3 com a pasta de uma cópia sem trabalho: só INFORMA, sem FALTA",
                       f"INFORMA: a cópia de candidata {copias}/c2 não tem trabalho" in saida and sem_falta(saida), saida))

    raiz = produto_instalado("selo-trabalho-guardado")
    fora = base / "fora-do-selo"
    git(raiz, "worktree", "add", "-q", "-b", "guardado/g1", str(fora), "HEAD")
    escrever(fora, "src/telas/guardada.js", "trabalho guardado\n")
    git(fora, "add", "-A")
    git(fora, "commit", "-q", "-m", "trabalho guardado de uma cópia")
    git(raiz, "worktree", "remove", "--force", str(fora))
    saida = das_copias(raiz)
    resultados.append(("23/12 o selo da Camada 3 com trabalho guardado num ramo e não entregue: FALTA, com o comando de retomar",
                       "FALTA: há trabalho guardado e não entregue no ramo guardado/g1 (1 arquivo(s): src/telas/guardada.js)" in saida
                       and "sh esteira cronos --retomar guardado/g1" in saida, saida))
    return resultados


def casos_do_laudo(base: Path) -> list[tuple[str, bool, str]]:
    """25/12: o selo da Camada 6 e o da 7 esperam o laudo de segurança em ordem. O laudo de cada caso é de verdade: quem grava é o `montar`."""
    for nome in [n for n in os.environ if n.startswith("GIT_")]:  # no gancho do envio, elas apontariam para o repositório de verdade
        del os.environ[nome]
    especificacao = importlib.util.spec_from_file_location("laudo_do_pulso", MOTOR / "ganchos" / "laudo.py")
    laudo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(laudo)
    resultados: list[tuple[str, bool, str]] = []
    pasta_do_laudo = ".delta-11/laudo-de-seguranca"
    porta = "python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py laudo"
    resumo, lugar = "RESUMO-QUE-NAO-PODE-SAIR", "src/lugar-que-nao-pode-sair.js"
    vence, venceu = (date.today() + timedelta(days=30)).isoformat(), (date.today() - timedelta(days=2)).isoformat()
    sem_laudo = (f"não há laudo de segurança desta versão: o CRONOS pede a auditoria com `sh esteira auditoria` e, com os achados escritos, "
                 f"o ATLAS roda `{porta} montar`.")
    sem_entrega = ("não há versão entregue para conferir com o laudo de segurança (sem git, sem commit, ou com mudança do produto fora da "
                   "esteira): entregue o que mudou e confira de novo.")
    torto = f"o laudo.json do laudo de segurança não se lê como deve: o ATLAS roda `{porta} montar` de novo."
    montar_de_novo = f"o ATLAS roda `{porta} montar` de novo."
    fim_do_aberto = "Cada um se corrige e se reconfere, ou recebe a decisão dele no laudo."

    def novo(nome: str, *quadros: str, selados: tuple = ()) -> Path:
        (base / "laudo" / nome).mkdir(parents=True)
        raiz = produto_de_mentira(base / "laudo" / nome)
        for quadro in (*quadros, *selados):
            escrever(raiz, f".delta-11/quadro/{quadro}/abertura.md", "# Abertura\n\nAberta: 2026-12-25 10:00. Tamanho: pequeno.\n")
        for quadro in selados:
            escrever(raiz, f".delta-11/quadro/{quadro}/selo.md", "Decisão: SELADO\n")
        return raiz

    def achados(raiz: Path, quem: str, texto: str) -> None:
        escrever(raiz, f"{pasta_do_laudo}/achados/{quem}.md", texto)

    def rodar_calado(programa, raiz: Path) -> None:
        dito = io.StringIO()
        with contextlib.redirect_stdout(dito):
            codigo = programa(raiz)
        if codigo != 0:
            raise RuntimeError(f"o laudo do pulso não se montou: {dito.getvalue()}")

    def auditar(raiz: Path, inspetor: str = "Li tudo.\n", destruidor: str = "Ataquei tudo.\n", decisoes: str = "", quem: str = "inspetor-9") -> None:
        laudo.gravar_a_versao_auditada(raiz, laudo.versao_do_produto(raiz))
        achados(raiz, quem, inspetor)
        achados(raiz, "destruidor-1", destruidor)
        if decisoes:
            escrever(raiz, f"{pasta_do_laudo}/decisoes.md", decisoes)
        rodar_calado(laudo.montar, raiz)

    def entregar(raiz: Path, texto: str) -> str:
        """Entrega uma mudança do produto e devolve o commit dela."""
        escrever(raiz, "src/app.js", texto)
        git(raiz, "add", "-A")
        git(raiz, "commit", "-q", "-m", "entrega")
        return conferencia.git(raiz, "rev-parse", "HEAD").strip()

    def curta(raiz: Path) -> str:
        return laudo.versao_do_produto(raiz)[:12]

    def em_ordem(raiz: Path) -> str:
        return f"OK: o laudo de segurança vale para a versão {curta(raiz)}, sem achado em aberto."

    def final_em_ordem(raiz: Path) -> str:
        return f"OK: a versão final foi conferida na versão {curta(raiz)}."

    def sem_final(raiz: Path) -> str:
        return f"a versão final não foi conferida na versão {curta(raiz)}: o ATLAS roda `{porta} versao-final`."

    def achado(gravidade: str) -> str:
        return f"Achado: {gravidade} | acesso | {lugar}:3 | {resumo}\n"

    def caso(nome: str, raiz: Path, quadro: str, esperadas: list[str]) -> None:
        linhas = conferencia.conferir_o_laudo(raiz, quadro)
        resultados.append((f"laudo: {nome}", linhas == esperadas, "\n".join(["saiu:", *linhas, "esperado:", *esperadas])))

    # ---- que quadro pede o quê, sem laudo nenhum
    raiz = novo("tabela", "camada-5", "camada-6", "camada-7")
    for selada in (False, True):
        if selada:
            escrever(raiz, ".delta-11/quadro/camada-7/selo.md", "Decisão: SELADO\n")
        quando = "com a 7 selada" if selada else "com a 7 sem selo"
        for quadro in ("pedido-ajuste", "pedido-ajuste-r1", "camada-1", "camada-2", "camada-3", "camada-4", "camada-4-r2", "camada-5", "camada-5-r1",
                       "camada-6", "camada-6-r2", "camada-6-r10", "camada-7", "camada-7-r1"):
            numero = int(quadro[7]) if quadro.startswith("camada-") else 0
            pede_o_laudo, pede_a_final = numero >= 6 or (selada and numero > 0), numero == 7 or (selada and numero > 0)
            marca = "INFORMA" if numero <= 4 else "FALTA"
            caso(f"{quando}, o quadro {quadro} {'diz ' + marca if pede_o_laudo else 'não fala de laudo'}", raiz, quadro,
                 ([f"{marca}: {sem_laudo}"] if pede_o_laudo else []) + ([f"{marca}: {sem_final(raiz)}"] if pede_a_final else []))
    raiz = novo("selo-negado", "camada-1", "camada-7")
    escrever(raiz, ".delta-11/quadro/camada-7/selo.md", "Decisão: BLOQUEADO\n")
    escrever(raiz, ".delta-11/quadro/camada-7-r1/abertura.md", "# Abertura\n")
    antes = conferencia.conferir_o_laudo(raiz, "camada-5")
    escrever(raiz, ".delta-11/quadro/camada-7-r1/selo.md", "Decisão: SELADO\n")
    depois = conferencia.conferir_o_laudo(raiz, "camada-5")
    resultados.append(("laudo: a 7 bloqueada não conta como selada, e a 7 selada só na reaberta conta",
                       antes == [] and depois == [f"FALTA: {sem_laudo}", f"FALTA: {sem_final(raiz)}"], "\n".join([*antes, "---", *depois])))

    # ---- ligada na conferência inteira, com o código de saída
    raiz = novo("ponta-a-ponta", "camada-5", "camada-7", selados=("camada-6",))
    codigo, texto = rodar_a_conferencia(raiz, "camada-7")
    resultados.append(("laudo: a 6 selada antes da regra e a 7 aberta sem laudo: FALTA na conferência da 7, com código 1",
                       codigo == 1 and f"FALTA: {sem_laudo}" in texto.splitlines(), texto))
    _, texto = rodar_a_conferencia(raiz, "camada-5")
    resultados.append(("laudo: de ponta a ponta, a Camada 5 de produto novo não fala de laudo", "OK: a abertura existe." in texto and "laudo" not in texto, texto))
    devendo = conferencia.camadas_que_devem(raiz)
    resultados.append(("laudo: a falta dele nunca entra no que as camadas devem (travaria o trabalho em curso, não só o próximo selo)",
                       len(devendo) > 0 and "laudo" not in str(devendo), str(devendo)))
    auditar(raiz)
    rodar_calado(laudo.conferir_a_versao_final, raiz)
    antes = sorted((c.relative_to(raiz).as_posix(), c.read_bytes()) for c in (raiz / pasta_do_laudo).rglob("*") if c.is_file())
    codigo, texto = rodar_a_conferencia(raiz, "camada-7")
    depois = sorted((c.relative_to(raiz).as_posix(), c.read_bytes()) for c in (raiz / pasta_do_laudo).rglob("*") if c.is_file())
    resultados.append(("laudo: o laudo carrega a conferência de volta e o círculo não entra em laço: os dois OK saem, sem FALTA de laudo",
                       em_ordem(raiz) in texto.splitlines() and final_em_ordem(raiz) in texto.splitlines()
                       and not re.search(r"^FALTA.*(laudo|versão final)", texto, re.M), texto))
    resultados.append(("laudo: a conferência só lê: a pasta do laudo fica igual, byte a byte", antes == depois and len(antes) == 5, str([a for a, _ in antes])))

    # ---- sem o programa do laudo ao lado
    sozinha = base / "laudo" / "conferencia-sozinha"
    shutil.copytree(CONFERENCIA.parent, sozinha, ignore=shutil.ignore_patterns("laudo.py", "__pycache__", "vivos"))

    def rodar_sozinha(quadro: str):
        return subprocess.run([sys.executable, "-I", "-B", str(sozinha / "conferencia.py"), quadro], cwd=raiz, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=300)

    def nao_carregou(texto: str, peca: str, erro: str) -> bool:
        ditas = [l for l in texto.splitlines() if l.startswith("FALTA: a peça ")]
        return (len(ditas) == 1 and ditas[0].startswith(f"FALTA: a peça {peca} do motor do Delta-11 não carregou ({erro}: ")
                and ditas[0].endswith("rode o instalador com --atualizar (quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`)."))

    feito = rodar_sozinha("camada-6")
    resultados.append(("laudo: sem o laudo.py ao lado, FALTA que manda atualizar, sem traceback",
                       feito.returncode == 1 and nao_carregou(feito.stdout, "laudo.py", "ModuleNotFoundError") and not feito.stderr, feito.stdout + feito.stderr))
    feito = rodar_sozinha("camada-5")
    resultados.append(("laudo: sem o laudo.py ao lado, o quadro que não pede laudo nem tenta carregar",
                       "OK: a abertura existe." in feito.stdout and "laudo" not in feito.stdout and not feito.stderr, feito.stdout + feito.stderr))
    for texto_do_programa, erro, peca in (("def quebrado(:\n", "SyntaxError", "laudo.py"),
                                          ("import modulo_que_nao_existe_no_pulso\n", "ModuleNotFoundError", "modulo_que_nao_existe_no_pulso.py")):
        (sozinha / "laudo.py").write_text(texto_do_programa, encoding="utf-8")
        feito = rodar_sozinha("camada-6")
        resultados.append((f"laudo: o laudo.py que não carrega ({erro}): FALTA que manda atualizar, sem traceback",
                           feito.returncode == 1 and nao_carregou(feito.stdout, peca, erro) and not feito.stderr, feito.stdout + feito.stderr))

    # ---- a versão de que o laudo fala
    raiz = novo("versao", "camada-6", "camada-7")
    auditar(raiz)
    caso("da versão entregue, sem achado: OK", raiz, "camada-6", [em_ordem(raiz)])
    caso("na 7, sem a versão final conferida: FALTA só dela", raiz, "camada-7", [f"FALTA: {sem_final(raiz)}", em_ordem(raiz)])
    rodar_calado(laudo.conferir_a_versao_final, raiz)
    caso("na 7, com a versão final conferida: OK", raiz, "camada-7", [em_ordem(raiz), final_em_ordem(raiz)])
    caminho_da_final = f"{pasta_do_laudo}/versao-final.json"
    boa = json.loads((raiz / caminho_da_final).read_text(encoding="utf-8"))
    aviso = {"nome": resumo, "versao": "1.0.0", "gravidade": "média", "falha": "GHSA-de-mentira"}
    escrever(raiz, caminho_da_final, json.dumps({**boa, "bibliotecas": {"consultadas": 3, "avisos": [aviso, aviso]}}))
    caso("a versão final com avisos de biblioteca: INFORMA só com a contagem e o arquivo", raiz, "camada-7",
         [em_ordem(raiz), final_em_ordem(raiz), f"INFORMA: 2 aviso(s) de biblioteca na versão final: estão em {caminho_da_final}."])
    for nome, bibliotecas in (("sem o campo", None), ("em lista", [aviso]), ("sem os avisos", {"consultadas": 0}), ("com os avisos em número", {"avisos": 2}),
                              ("com os avisos em texto", {"avisos": resumo})):
        escrever(raiz, caminho_da_final, json.dumps({**boa, "bibliotecas": bibliotecas}))
        caso(f"versao-final.json com as bibliotecas tortas ({nome}): FALTA, sem traceback", raiz, "camada-7",
             [f"FALTA: o versao-final.json do laudo de segurança não se lê como deve: o ATLAS roda `{porta} versao-final` de novo.", em_ordem(raiz)])
    escrever(raiz, caminho_da_final, json.dumps(boa))
    escrever(raiz, "src/novo.js", "fora da esteira\n")
    caso("mudança do produto não entregue: FALTA, nunca vale para versão nenhuma", raiz, "camada-7",
         [f"FALTA: {sem_entrega}", f"FALTA: a versão final não foi conferida: o ATLAS roda `{porta} versao-final` depois da entrega."])
    (raiz / "src/novo.js").unlink()
    da_auditoria = curta(raiz)
    entregar(raiz, "mudou\n")
    outra = (f"o laudo é da versão {da_auditoria} e o produto mudou sem ser correção de achado (agora é a {curta(raiz)}): peça a auditoria desta "
             f"versão com `sh esteira auditoria` e, com os achados escritos, o ATLAS roda `{porta} montar`.")
    caso("de outra versão: FALTA com as duas versões; a versão final antiga também não vale", raiz, "camada-7",
         [f"FALTA: {outra}", f"FALTA: {sem_final(raiz)}"])
    escrever(raiz, ".delta-11/quadro/camada-7/selo.md", "Decisão: SELADO\n")
    caso("de outra versão, na Camada 3 reaberta depois do lançamento: só INFORMA", raiz, "camada-3-r1", [f"INFORMA: {outra}", f"INFORMA: {sem_final(raiz)}"])
    escrever(raiz, f"{pasta_do_laudo}/versao-final.json", "[torto")
    caso("versao-final.json torto: vale como não conferida", raiz, "camada-5", [f"FALTA: {outra}", f"FALTA: {sem_final(raiz)}"])
    raiz = novo("sem-git", "camada-6")
    auditar(raiz)
    os.rename(raiz / ".git", raiz.parent / "git-guardado")
    caso("produto sem git: FALTA, mesmo com o laudo gravado", raiz, "camada-6", [f"FALTA: {sem_entrega}"])

    # ---- a situação de cada achado, na hora
    for gravidade, decisao, aberto in (("alto", "", True), ("médio", "", True), ("baixo", "", True), ("crítico", "", True),
                                       ("alto", f"Risco aceito: inspetor-9-1 | o dono sabe | {vence}\n", False),
                                       ("alto", f"Risco aceito: inspetor-9-1 | o dono sabe | {venceu}\n", True),
                                       ("alto", "Alarme falso: inspetor-9-1 | a rota não existe\n", False),
                                       ("médio", "Decidido não fazer: inspetor-9-1 | não vale o custo\n", False)):
        raiz = novo(f"achado-{len(resultados)}", "camada-6")
        auditar(raiz, inspetor=achado(gravidade), decisoes=decisao)
        como = decisao.split(":")[0].lower() + (" vencido" if aberto and decisao else "") if decisao else "sem decisão"
        caso(f"achado {gravidade}, {como}: {'FALTA com o número e a gravidade' if aberto else 'OK'}", raiz, "camada-6",
             [f"FALTA: 1 achado(s) de segurança em aberto: inspetor-9-1 ({gravidade}). {fim_do_aberto}"] if aberto else [em_ordem(raiz)])
    raiz = novo("corrigido", "camada-6")
    auditar(raiz, inspetor=achado("alto"), destruidor=achado("baixo"))
    caso("dois achados abertos: uma linha, com os dois", raiz, "camada-6",
         [f"FALTA: 2 achado(s) de segurança em aberto: destruidor-1-1 (baixo), inspetor-9-1 (alto). {fim_do_aberto}"])
    escrever(raiz, f"{pasta_do_laudo}/decisoes.md", "Decidido não fazer: destruidor-1-1 | não vale o custo\n")
    commit = entregar(raiz, "corrigido\n")
    achados(raiz, "inspetor-9", achado("alto") + f"Reconferido: inspetor-9-1 | {commit}\n")
    so_um = conferencia.conferir_o_laudo(raiz, "camada-6")
    achados(raiz, "destruidor-1", achado("baixo") + f"Reconferido: inspetor-9-1 | {commit}\n")
    caso("achado corrigido, reconferido pelos dois na versão nova: OK sem montar outra vez", raiz, "camada-6", [em_ordem(raiz)])
    resultados.append(("laudo: reconferido por um só: o achado segue aberto e a versão nova não vale",
                       len(so_um) == 2 and "o produto mudou sem ser correção de achado" in so_um[0] and "em aberto: inspetor-9-1 (alto)." in so_um[1], "\n".join(so_um)))

    # ---- o que mudou depois do laudo
    raiz = novo("mudou", "camada-6")
    auditar(raiz, inspetor=achado("médio") + achado("baixo"),
            decisoes="Decidido não fazer: inspetor-9-1 | não vale\nDecidido não fazer: inspetor-9-2 | não vale\n")
    for nome, texto_novo, qual in (("outro resumo", achado("médio").replace("RESUMO", "OUTRO") + achado("baixo"), "inspetor-9-1 (médio)"),
                                   ("outro assunto", achado("médio").replace("acesso", "sessão") + achado("baixo"), "inspetor-9-1 (médio)"),
                                   ("outro lugar", achado("médio").replace(":3", ":4") + achado("baixo"), "inspetor-9-1 (médio)"),
                                   ("outra gravidade", achado("baixo") + achado("baixo"), "inspetor-9-1 (médio)")):
        achados(raiz, "inspetor-9", texto_novo)
        caso(f"achado com {nome} desde o laudo: FALTA", raiz, "camada-6",
             [f"FALTA: 1 achado(s) mudaram ou sumiram desde o laudo: {qual}: {montar_de_novo}"])
    escrever(raiz, f"{pasta_do_laudo}/decisoes.md", "Decidido não fazer: inspetor-9-1 | não vale\n")
    achados(raiz, "inspetor-9", achado("médio"))
    caso("achado que sumiu desde o laudo: FALTA", raiz, "camada-6",
         [f"FALTA: 1 achado(s) mudaram ou sumiram desde o laudo: inspetor-9-2 (baixo): {montar_de_novo}"])
    achados(raiz, "inspetor-9", achado("médio") + achado("baixo") + "Achado: alto | só dois campos\n")
    escrever(raiz, f"{pasta_do_laudo}/decisoes.md", "Decidido não fazer: inspetor-9-1 | não vale\nDecidido não fazer: inspetor-9-2 | não vale\n"
             "Risco aceito: inspetor-9-1\n")
    linhas = conferencia.conferir_o_laudo(raiz, "camada-6")
    resultados.append(("laudo: linha torta de achado e de decisão: uma FALTA para cada, com o arquivo e a linha",
                       len(linhas) == 2 and linhas[0].startswith("FALTA: linha recusada no laudo de segurança: achados/inspetor-9.md:3: fora da forma")
                       and linhas[1].startswith("FALTA: linha recusada no laudo de segurança: decisoes.md:3: fora da forma"), "\n".join(linhas)))

    # ---- o não testado
    raiz = novo("nao-testado", "camada-6")
    auditar(raiz, inspetor=f"Não testado: {resumo} | sem conta\n", destruidor="Não testado: a carga | sem ambiente\n")
    caso("o que não foi testado só INFORMA, com a contagem", raiz, "camada-6",
         [em_ordem(raiz), f"INFORMA: 2 item(ns) não testado(s) na auditoria de segurança: estão em {pasta_do_laudo}/laudo.json."])

    # ---- o laudo.json que não se lê
    raiz = novo("torto", "camada-6")
    auditar(raiz, inspetor=achado("médio"), decisoes="Decidido não fazer: inspetor-9-1 | não vale\n")
    bom = (raiz / pasta_do_laudo / "laudo.json").read_text(encoding="utf-8")

    def com(**campos) -> str:
        return json.dumps({**json.loads(bom), **campos})

    for nome, conteudo in (("JSON cortado", bom[:40]), ("vazio", ""), ("uma lista", "[]"), ("sem a versão", com(versao=None)), ("versão curta", com(versao="abc")),
                           ("versão em lista", com(versao=[])), ("achados que não são lista", com(achados={})), ("achado que não é registro", com(achados=["x"])),
                           ("achado com número estranho", com(achados=[{"numero": resumo, "gravidade": "alto"}])),
                           ("achado com gravidade estranha", com(achados=[{"numero": "inspetor-9-1", "gravidade": resumo}])),
                           ("não testado que não é lista", com(nao_testado=3)), ("arquivos da auditoria que não são lista", com(arquivos_da_auditoria=None)),
                           ("arquivo da auditoria que não é texto", com(arquivos_da_auditoria=[1])), ("aninhado sem fim", "[" * 200000)):
        escrever(raiz, f"{pasta_do_laudo}/laudo.json", conteudo)
        caso(f"laudo.json torto ({nome}): FALTA, sem traceback", raiz, "camada-6", [f"FALTA: {torto}"])
    (raiz / pasta_do_laudo / "laudo.json").write_bytes(b"\xff\xfe\x00")
    caso("laudo.json que não é texto: FALTA, sem traceback", raiz, "camada-6", [f"FALTA: {torto}"])

    # ---- o que não se consegue abrir
    (raiz / pasta_do_laudo / "laudo.json").unlink()
    (raiz / pasta_do_laudo / "laudo.json").mkdir()
    linhas = conferencia.conferir_o_laudo(raiz, "camada-6")
    resultados.append(("laudo: o laudo.json que não se deixa abrir: FALTA com o nome e o erro, sem traceback",
                       len(linhas) == 1 and re.fullmatch(r"FALTA: não consegui abrir \.delta-11/laudo-de-seguranca/laudo\.json "
                                                         r"\((PermissionError\): confira se o programa tem permissão de ler ali|IsADirectoryError\): .*directory)\.",
                                                         linhas[0], re.IGNORECASE) is not None, "\n".join(linhas)))
    raiz = novo("sem-permissao", "camada-6", selados=("camada-7",))
    auditar(raiz)
    outra_conferencia = carregar_a_conferencia()

    def nao_abre(_raiz):
        raise PermissionError(13, "negado", str(raiz / "src" / "app.js"))

    def laudo_que_nao_abre():
        nao_abriu = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(nao_abriu)
        nao_abriu.ler_os_achados = nao_abre
        return nao_abriu

    outra_conferencia.carregar_o_laudo = laudo_que_nao_abre
    for quadro, marca in (("camada-6", "FALTA"), ("camada-2", "INFORMA")):
        linhas = outra_conferencia.conferir_o_laudo(raiz, quadro)
        resultados.append((f"laudo: o erro de leitura vindo do laudo vira {marca} no quadro {quadro}, nunca traceback",
                           linhas == [f"{marca}: não consegui abrir src/app.js (PermissionError): confira se o programa tem permissão de ler ali."], "\n".join(linhas)))

    # ---- o selo da 7 que não se abre: uma pasta no lugar do arquivo dá erro de leitura nos três sistemas
    raiz = novo("selo-que-nao-abre", "camada-1", "camada-5", "camada-6", "camada-7", "pedido-ajuste")
    auditar(raiz)
    (raiz / ".delta-11/quadro/camada-7/selo.md").mkdir()
    try:
        (raiz / ".delta-11/quadro/camada-7/selo.md").read_text(encoding="utf-8")
        erro_do_selo = "sem erro"
    except OSError as erro:
        # PermissionError no Windows; IsADirectoryError no Mac e no Linux, onde o conselho da permissão não cabe
        o_que_houve = "confira se o programa tem permissão de ler ali" if isinstance(erro, PermissionError) else erro.strerror
        erro_do_selo = f"({type(erro).__name__}): {o_que_houve}."
    sem_selo = (f"não sei se a Camada 7 está selada: não consegui abrir .delta-11/quadro/camada-7/selo.md {erro_do_selo}")
    for quadro, esperadas in (("pedido-ajuste", []), ("camada-1", [f"INFORMA: {sem_selo}"]), ("camada-4-r1", [f"INFORMA: {sem_selo}"]),
                              ("camada-5", [f"FALTA: {sem_selo}"]), ("camada-6", [f"FALTA: {sem_selo}", em_ordem(raiz)]),
                              ("camada-7", [f"FALTA: {sem_selo}", f"FALTA: {sem_final(raiz)}", em_ordem(raiz)])):
        try:
            caso(f"com o selo da 7 que não se abre, o quadro {quadro} não cai", raiz, quadro, esperadas)
        except OSError as erro:
            resultados.append((f"laudo: com o selo da 7 que não se abre, o quadro {quadro} não cai", False, f"traceback: {type(erro).__name__}"))
    codigo, texto = rodar_a_conferencia(raiz, "camada-5")
    resultados.append(("laudo: com o selo da 7 que não se abre, a conferência inteira da 5 nega sem traceback",
                       codigo == 1 and f"FALTA: {sem_selo}" in texto.splitlines() and "Traceback" not in texto, texto))
    escrever(raiz, ".delta-11/quadro/camada-7-r1/abertura.md", "# Abertura\n")
    escrever(raiz, ".delta-11/quadro/camada-7-r1/selo.md", "Decisão: SELADO\n")
    try:
        caso("um selo da 7 que não se abre e outro que diz SELADO: a 7 está selada", raiz, "camada-5", [f"FALTA: {sem_final(raiz)}", em_ordem(raiz)])
    except OSError as erro:
        resultados.append(("laudo: um selo da 7 que não se abre e outro que diz SELADO: a 7 está selada", False, f"traceback: {type(erro).__name__}"))

    # ---- quem audita não aprovou na Camada 5
    aprovada = f"Versão aprovada: {'a' * 40}/{'b' * 40}\n"
    for nome, onde, linha, conta in (
            ("em linhas/ da Camada 5", "camada-5/linhas/inspetor-9.md", aprovada, True),
            ("em linhas/ da Camada 5 reaberta", "camada-5-r1/linhas/inspetor-9.md", aprovada, True),
            ("em linhas/ do quadro de uma equipe", "funcionalidade-loja/linhas/inspetor-9.md", aprovada, True),
            ("em candidatas/ da Camada 5", "camada-5/candidatas/copia-inspetor-9.md", aprovada, True),
            ("em candidatas/ de uma equipe, com hífen e número no nome da cópia", "funcionalidade-loja/candidatas/copia-2-b-inspetor-9.md", aprovada, True),
            ("na forma que a esteira também aceita (marca, caixa e espaço)", "camada-5/linhas/inspetor-9.md", f"- VERSÃO APROVADA : `{'a' * 40}`\n", True),
            ("com o código curto", "camada-5/linhas/inspetor-9.md", "Versão aprovada: abc1234\n", True),
            ("com um texto depois do código", "camada-5/linhas/inspetor-9.md", f"Versão aprovada: `{'a' * 40}` com uma ressalva\n", True),
            ("com as duas partes do código entre crases", "camada-5/linhas/inspetor-9.md", f"Versão aprovada: `{'a' * 40}/{'b' * 40}` e pronto\n", True),
            ("com o código de 64 letras (repositório em SHA-256)", "camada-5/linhas/inspetor-9.md", f"Versão aprovada: {'a' * 64}\n", True),
            ("com o código de 64 letras entre crases", "camada-5/linhas/inspetor-9.md", f"Versão aprovada: `{'a' * 64}`\n", True),
            ("com um par de 64 letras", "camada-5/linhas/inspetor-9.md", f"Versão aprovada: {'a' * 64}/{'b' * 64}\n", True),
            ("com ponto depois do código", "camada-5/linhas/inspetor-9.md", "Versão aprovada: abc1234.\n", True),
            ("com vírgula depois do código", "camada-5/linhas/inspetor-9.md", "Versão aprovada: abc1234, ok\n", True),
            ("com 65 letras, que não é código", "camada-5/linhas/inspetor-9.md", f"Versão aprovada: {'a' * 65}\n", False),
            ("que diz nenhuma", "camada-5/linhas/inspetor-9.md", "Versão aprovada: nenhuma\n", False),
            ("que diz não", "camada-5/linhas/inspetor-9.md", "Versão aprovada: não\n", False),
            ("com código curto demais", "camada-5/linhas/inspetor-9.md", "Versão aprovada: abc123\n", False),
            ("com palavra que só começa como código", "camada-5/linhas/inspetor-9.md", "Versão aprovada: abcdefabcoisa\n", False),
            ("com o código no meio do texto", "camada-5/linhas/inspetor-9.md", f"Versão aprovada: nenhuma, nem a {'a' * 40}\n", False),
            ("na pasta antiga camada-4-5-r1", "camada-4-5-r1/linhas/inspetor-9.md", aprovada, True),
            ("na pasta antiga camada-5-6", "camada-5-6/candidatas/copia-inspetor-9.md", aprovada, True),
            ("na pasta antiga camada-3-6", "camada-3-6/linhas/inspetor-9.md", aprovada, True),
            ("na pasta antiga camada-3-4-6, que passa pela 5", "camada-3-4-6/linhas/inspetor-9.md", aprovada, True),
            ("na pasta antiga camada-6-7", "camada-6-7/linhas/inspetor-9.md", aprovada, False),
            ("na pasta antiga camada-1-2-r5", "camada-1-2-r5/linhas/inspetor-9.md", aprovada, False),
            ("na Camada 4", "camada-4/linhas/inspetor-9.md", aprovada, False),
            ("de outro número, que começa igual", "camada-5/linhas/inspetor-91.md", aprovada, False),
            ("de outro número, que termina igual", "camada-5/candidatas/copia-inspetor-19.md", aprovada, False),
            ("de outro papel", "camada-5/linhas/shield-9.md", aprovada, False),
            ("sem versão nenhuma escrita", "camada-5/linhas/inspetor-9.md", "Versão aprovada:\nVersão aprovada: <versão>\n", False),
            ("só citada no meio de uma frase", "camada-5/linhas/inspetor-9.md", "não escrevi Versão aprovada: nesta linha\n", False),
            ("com devolução em vez de aprovação", "camada-5/linhas/inspetor-9.md", "Devolver para correção: src/app.js\n", False)):
        raiz = novo(f"auditor-{len(resultados)}", "camada-6")
        escrever(raiz, f".delta-11/quadro/{onde}", linha)
        auditar(raiz)
        caso(f"o INSPETOR da auditoria com aprovação {nome}: {'FALTA' if conta else 'não conta'}", raiz, "camada-6",
             [f"FALTA: quem audita não pode ter aprovado versão na Camada 5: o inspetor-9 auditou e aprovou em .delta-11/quadro/{onde}. "
              "A auditoria é de um INSPETOR com número que nunca aprovou nela."] if conta else [em_ordem(raiz)])

    # ---- o INSPETOR que escreveu achado depois do `montar` também audita; o de uma auditoria antiga, que depois aprovou, não é acusado
    raiz = novo("auditor-depois-do-laudo", "camada-5", "camada-6")
    auditar(raiz)
    escrever(raiz, ".delta-11/quadro/camada-5/linhas/inspetor-8.md", aprovada)
    achados(raiz, "inspetor-8", achado("médio"))
    escrever(raiz, f"{pasta_do_laudo}/decisoes.md", "Decidido não fazer: inspetor-8-1 | não vale o custo\n")
    caso("o INSPETOR com achado escrito depois do montar, que aprovou na 5: FALTA já", raiz, "camada-6",
         ["FALTA: quem audita não pode ter aprovado versão na Camada 5: o inspetor-8 auditou e aprovou em .delta-11/quadro/camada-5/linhas/inspetor-8.md. "
          "A auditoria é de um INSPETOR com número que nunca aprovou nela."])
    # O nome com a pasta do quadro (`<X>-inspetor-<n>.md`): o número do INSPETOR continua lido, na auditoria e no achado novo.
    raiz = novo("auditor-com-o-quadro-no-nome", "camada-5", "camada-6")
    escrever(raiz, ".delta-11/quadro/camada-5/linhas/inspetor-9.md", aprovada)
    auditar(raiz, quem="camada-6-inspetor-9")
    caso("o INSPETOR da auditoria, com a pasta do quadro no nome, que aprovou na 5: FALTA", raiz, "camada-6",
         ["FALTA: quem audita não pode ter aprovado versão na Camada 5: o inspetor-9 auditou e aprovou em .delta-11/quadro/camada-5/linhas/inspetor-9.md. "
          "A auditoria é de um INSPETOR com número que nunca aprovou nela."])
    raiz = novo("auditor-novo-com-o-quadro-no-nome", "camada-5", "camada-6")
    auditar(raiz)
    escrever(raiz, ".delta-11/quadro/camada-5/linhas/inspetor-8.md", aprovada)
    achados(raiz, "camada-6-inspetor-8", achado("médio"))
    escrever(raiz, f"{pasta_do_laudo}/decisoes.md", "Decidido não fazer: camada-6-inspetor-8-1 | não vale o custo\n")
    caso("o INSPETOR com achado novo, com a pasta do quadro no nome, que aprovou na 5: FALTA já", raiz, "camada-6",
         ["FALTA: quem audita não pode ter aprovado versão na Camada 5: o inspetor-8 auditou e aprovou em .delta-11/quadro/camada-5/linhas/inspetor-8.md. "
          "A auditoria é de um INSPETOR com número que nunca aprovou nela."])
    raiz = novo("auditor-antigo", "camada-5-r1", "camada-6")
    achados(raiz, "inspetor-8", achado("médio"))
    auditar(raiz, decisoes="Decidido não fazer: inspetor-8-1 | não vale o custo\n")
    gravado = json.loads((raiz / pasta_do_laudo / "laudo.json").read_text(encoding="utf-8"))
    gravado["arquivos_da_auditoria"] = [a for a in gravado["arquivos_da_auditoria"] if "inspetor-8" not in a]  # a auditoria desta versão foi do 9
    escrever(raiz, f"{pasta_do_laudo}/laudo.json", json.dumps(gravado))
    escrever(raiz, ".delta-11/quadro/camada-5-r1/linhas/inspetor-8.md", aprovada)
    caso("o INSPETOR de uma auditoria antiga, que depois aprovou na 5 reaberta: não é acusado", raiz, "camada-6", [em_ordem(raiz)])

    # ---- o que não se deixa ler: por permissão de verdade (`chmod`, só no Mac e no Linux) e pela leitura trocada, que vale nos três sistemas
    da_permissao = os.name != "nt" and os.geteuid() != 0  # o Windows não tira a leitura pelo `chmod`, e o administrador lê tudo

    @contextlib.contextmanager
    def fechado(caminho: Path, modo: int = 0):
        antes = caminho.stat().st_mode
        caminho.chmod(modo)
        try:
            yield
        finally:
            caminho.chmod(antes)  # senão a pasta temporária não se apaga

    @contextlib.contextmanager
    def leitura_negada(fechado_aqui: Path):
        """Ler `fechado_aqui`, ou o que está dentro dele, levanta PermissionError."""
        def negar(funcao):
            def nova(caminho=".", *args, **opcoes):
                if isinstance(caminho, (str, os.PathLike)):
                    onde = Path(os.path.normpath(caminho))  # o link `../` deixa `site/../` no caminho
                    if onde == fechado_aqui or fechado_aqui in onde.parents:
                        raise PermissionError(13, "negado", str(caminho))
                return funcao(caminho, *args, **opcoes)
            return nova
        trocas = [(Path, "read_text"), (Path, "iterdir"), (os, "listdir"), (os, "scandir")]
        antigas = [getattr(onde, nome) for onde, nome in trocas]
        for (onde, nome), antiga in zip(trocas, antigas):
            setattr(onde, nome, negar(antiga))
        try:
            yield
        finally:
            for (onde, nome), antiga in zip(trocas, antigas):
                setattr(onde, nome, antiga)

    @contextlib.contextmanager
    def olhar_negado(pasta: Path):
        """Perguntar o que há dentro da pasta levanta PermissionError, como no Python 3.9 com a pasta fechada (o novo responde "não há")."""
        def negar(funcao):
            def nova(caminho, *args, **opcoes):
                if pasta in caminho.parents:
                    raise PermissionError(13, "negado", str(caminho))
                return funcao(caminho, *args, **opcoes)
            return nova
        antigas = {nome: getattr(Path, nome) for nome in ("stat", "exists", "is_file", "is_dir")}
        for nome, antiga in antigas.items():
            setattr(Path, nome, negar(antiga))
        lexists = os.path.lexists
        os.path.lexists = lambda caminho: pasta not in Path(caminho).parents and lexists(caminho)
        try:
            yield
        finally:
            for nome, antiga in antigas.items():
                setattr(Path, nome, antiga)
            os.path.lexists = lexists

    def sem_leitura(nome: str, raiz: Path, quadro: str, alvo: str, esperadas: list[str], proibidas: tuple = (), modo: int = 0, olhar: bool = True) -> None:
        """A conferência inteira, com `alvo` sem leitura, diz cada linha esperada e nenhuma proibida, sem cair; com FALTA esperada, nega o selo.
        Com `olhar=False`, a leitura trocada nega também a pergunta do que há dentro dele."""
        def certo(linhas: list[str]) -> bool:
            return all(linhas.count(e) == 1 for e in esperadas) and not any(l.startswith(proibida) for l in linhas for proibida in proibidas)
        nega = any(e.startswith("FALTA") for e in esperadas)
        with leitura_negada(raiz / alvo), contextlib.nullcontext() if olhar else olhar_negado(raiz / alvo):
            try:
                linhas = conferencia.conferir(raiz, quadro)
            except OSError as erro:
                linhas = [f"traceback: {type(erro).__name__}: {erro}"]
        resultados.append((f"sem leitura (trocada): {nome}", certo(linhas), "\n".join(["esperado:", *esperadas, "saiu:", *linhas])))
        if not da_permissao:
            return
        with fechado(raiz / alvo, modo):
            feito = subprocess.run([sys.executable, "-I", "-B", str(CONFERENCIA), quadro], cwd=raiz, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace")
        resultados.append((f"sem leitura (chmod): {nome}", certo(feito.stdout.splitlines()) and not feito.stderr and (feito.returncode == 1 or not nega),
                           "\n".join(["esperado:", *esperadas, "saiu:", feito.stdout, feito.stderr[-400:]])))

    def nao_abriu(onde: str) -> str:
        return f"FALTA: não consegui abrir {onde} (PermissionError): confira se o programa tem permissão de ler ali."

    raiz = novo("setima-fechada", "camada-1-r1", "camada-5", "camada-5-r1", "camada-6", "camada-6-r1", selados=("camada-7",))
    auditar(raiz)
    nao_sei = ("não sei se a Camada 7 está selada: não consegui abrir .delta-11/quadro/camada-7/selo.md (PermissionError): confira se o programa tem "
               "permissão de ler ali.")
    for alvo, qual in ((".delta-11/quadro/camada-7/selo.md", "o selo da 7"), (".delta-11/quadro/camada-7", "a pasta da 7")):
        for quadro in ("camada-1-r1", "camada-5", "camada-5-r1", "camada-6", "camada-6-r1"):
            marca = "INFORMA" if quadro == "camada-1-r1" else "FALTA"
            sem_leitura(f"{qual}, a conferência inteira da {quadro}", raiz, quadro, alvo, [f"{marca}: {nao_sei}", "OK: a abertura existe."])
    escrever(raiz, "src/fora.js", "fora da esteira\n")
    sem_leitura("o selo da 7, com produto fora da esteira na 5 reaberta: segue FALTA", raiz, "camada-5-r1", ".delta-11/quadro/camada-7/selo.md",
                ["FALTA: produto na pasta sem entrar pela esteira: src/fora.js."])

    raiz = novo("setima-sem-abertura", "camada-5")
    auditar(raiz)
    escrever(raiz, ".delta-11/quadro/camada-7/selo.md", "Decisão: SELADO\n")
    caso("a pasta da 7 com o selo SELADO e sem abertura conta como selada, igual à esteira", raiz, "camada-5", [f"FALTA: {sem_final(raiz)}", em_ordem(raiz)])
    shutil.rmtree(raiz / ".delta-11/quadro")
    caso("sem a pasta do quadro não há 7 selada", raiz, "camada-5", [])

    # ---- a aprovação do auditor que não se deixa procurar
    raiz = novo("quinta-fechada", "camada-5", "camada-6")
    escrever(raiz, ".delta-11/quadro/camada-5/linhas/inspetor-9.md", aprovada)
    escrever(raiz, ".delta-11/quadro/camada-5/candidatas/copia-inspetor-9.md", aprovada)
    auditar(raiz)
    for alvo, dito in (("camada-5", "camada-5/linhas"), ("camada-5/linhas", "camada-5/linhas"), ("camada-5/candidatas", "camada-5/candidatas"),
                       ("camada-5/linhas/inspetor-9.md", "camada-5/linhas/inspetor-9.md")):
        sem_leitura(f"{alvo}: a conferência da 6 nega", raiz, "camada-6", f".delta-11/quadro/{alvo}", [nao_abriu(f".delta-11/quadro/{dito}")],
                    ("OK: o laudo",))
    if da_permissao:
        for modo, esperada in ((0, nao_abriu(".delta-11/quadro/camada-6")), (0o300, nao_abriu(".delta-11/quadro"))):
            with fechado(raiz / ".delta-11/quadro", modo):
                codigo, texto = rodar_a_conferencia(raiz, "camada-6")
            resultados.append((f"sem leitura (chmod {modo:o}): a pasta quadro/, FALTA que diz a pasta", codigo == 1 and esperada in texto.splitlines()
                               and "OK: o laudo" not in texto, texto))
    with leitura_negada(raiz / ".delta-11/quadro"):
        try:
            linhas = conferencia.conferir_o_laudo(raiz, "camada-6")
        except OSError as erro:
            linhas = [f"traceback: {type(erro).__name__}"]
    resultados.append(("sem leitura (trocada): a pasta quadro/, FALTA que diz a pasta", nao_abriu(".delta-11/quadro") in linhas, "\n".join(linhas)))

    raiz = novo("quinta-reaberta-fechada", "camada-5-r1", "camada-7", selados=("camada-7",))
    escrever(raiz, ".delta-11/quadro/camada-5-r1/linhas/inspetor-9.md", aprovada)
    auditar(raiz)
    sem_leitura("a linha do auditor no próprio quadro que se confere: dita uma vez só", raiz, "camada-5-r1", ".delta-11/quadro/camada-5-r1/linhas/inspetor-9.md",
                [nao_abriu(".delta-11/quadro/camada-5-r1/linhas/inspetor-9.md")])

    # ---- as linhas, os relatos e o resto do quadro que se confere
    raiz = novo("registro-fechado", "camada-5", "camada-6")
    escrever(raiz, ".delta-11/quadro/camada-5/linhas/shield-1.md", "uma linha da 5\n")
    escrever(raiz, ".delta-11/quadro/camada-6/quadro.md", "# Quadro\n\n| a | b | 2026-12-25 10:05 | 2026-12-25 10:06 | feito |\n")
    for linha in ("inspetor-9", "selador-1", "shield-1"):
        escrever(raiz, f".delta-11/quadro/camada-6/linhas/{linha}.md", "uma linha da 6\n")
    escrever(raiz, ".delta-11/quadro/camada-6/briefs/back.md", "faça\n")
    escrever(raiz, ".delta-11/estado/camada-6.md", "o estado\n")
    escrever(raiz, ".delta-11/esteira/back-2026-12-25-101500-001.log", ENTREGA_QUE_ENTROU)
    auditar(raiz)
    for alvo in ("quadro/camada-6/abertura.md", "quadro/camada-6/quadro.md", "quadro/camada-6/linhas/inspetor-9.md", "quadro/camada-6/linhas/selador-1.md",
                 "quadro/camada-6/linhas/shield-1.md", "quadro/camada-6/linhas", "quadro/camada-6/briefs/back.md", "quadro/camada-6",
                 "esteira/back-2026-12-25-101500-001.log", "esteira"):
        sem_leitura(f"{alvo}, no quadro que se confere: FALTA que diz qual", raiz, "camada-6", f".delta-11/{alvo}", [nao_abriu(f".delta-11/{alvo}")],
                    ("FALTA: a abertura da camada.", *(["OK: nenhuma linha do quadro trabalhando."] if alvo in ("quadro/camada-6/quadro.md", "quadro/camada-6")
                                                      else [])))
    cheio = (raiz / ".delta-11/quadro/camada-6/quadro.md").read_text(encoding="utf-8")
    escrever(raiz, ".delta-11/quadro/camada-6/quadro.md", "")
    linhas = conferencia.conferir(raiz, "camada-6")
    resultados.append(("o quadro.md vazio que se abre: nenhuma linha trabalhando", "OK: nenhuma linha do quadro trabalhando." in linhas, "\n".join(linhas)))
    escrever(raiz, ".delta-11/quadro/camada-6/quadro.md", cheio)

    def peso(raiz: Path, quadro: str) -> int:
        return sum(conferencia.palavras(a.read_text(encoding="utf-8")) for a in (raiz / ".delta-11/quadro" / quadro).rglob("*.md"))

    da_5, da_6 = peso(raiz, "camada-5"), peso(raiz, "camada-6")
    mais = "INFORMA: PESOU MAIS — o texto de processo desta camada tem {} palavras, contra {} na anterior; o CRONOS procura a rachadura."
    sem_leitura("uma linha da 6: o peso diz quantos ficaram de fora", raiz, "camada-6", ".delta-11/quadro/camada-6/linhas/shield-1.md",
                [mais.format(da_6 - 4, da_5) + " Fora da conta, por não se abrirem: 1 registro(s) desta camada e 0 da anterior."])
    sem_leitura("uma linha da 5, a camada anterior: só o peso fala dela", raiz, "camada-6", ".delta-11/quadro/camada-5/linhas/shield-1.md",
                [mais.format(da_6, da_5 - 4) + " Fora da conta, por não se abrirem: 0 registro(s) desta camada e 1 da anterior."],
                (nao_abriu(".delta-11/quadro/camada-5/linhas/shield-1.md"),))
    linhas = conferencia.conferir(raiz, "camada-6")
    resultados.append(("com tudo legível, o peso não fala de registro de fora", mais.format(da_6, da_5) in linhas, "\n".join(linhas)))

    # ---- o quadro de uma equipe que não se deixa ler: o selo da 5 não passa calado
    raiz = novo("equipe-fechada", "camada-5")
    escrever(raiz, ".delta-11/quadro/funcionalidade-loja/abertura.md", "# Abertura\n")
    escrever(raiz, ".delta-11/quadro/funcionalidade-loja/quadro.md", "situação: aberta\n")
    if da_permissao:
        with fechado(raiz / ".delta-11/quadro/funcionalidade-loja"):
            codigo, texto = rodar_a_conferencia(raiz, "camada-5")
        resultados.append(("sem leitura (chmod): a pasta de uma equipe, FALTA no selo da 5", codigo == 1 and "FALTA: não consegui abrir "
                           ".delta-11/quadro/funcionalidade-loja/" in texto, texto))
    sem_leitura("o quadro.md de uma equipe", raiz, "camada-5", ".delta-11/quadro/funcionalidade-loja/quadro.md",
                [nao_abriu(".delta-11/quadro/funcionalidade-loja/quadro.md")])

    # ---- o selo da Camada 1, que a conferência da Experiência lê na 1 reaberta
    raiz = novo("primeira-fechada", "camada-1-r1", selados=("camada-1",))
    shutil.rmtree(raiz / ".delta-11/quadro/camada-2")
    escrever(raiz, ".delta-11/luz.md", "6. Tipo: site\n\n## A cara do produto\n\nA direção `luz/amostras/clara/inicio.html`.\n")
    escrever(raiz, ".delta-11/luz/amostras/clara/inicio.html", "<p>oi</p>\n")
    sem_leitura("o selo da Camada 1, na 1 reaberta", raiz, "camada-1-r1", ".delta-11/quadro/camada-1/selo.md",
                [nao_abriu(".delta-11/quadro/camada-1/selo.md")])

    escrever(raiz, ".delta-11/quadro/camada-1-r1/selo.md", "Decisão: BLOQUEADO\n")
    sem_leitura("o selo da própria 1 reaberta: dito uma vez só", raiz, "camada-1-r1", ".delta-11/quadro/camada-1-r1/selo.md",
                [nao_abriu(".delta-11/quadro/camada-1-r1/selo.md")])

    # ---- a abertura da camada seguinte, que diz até onde vão os relatos desta: sem ela, o teste vermelho pode ser o da outra
    raiz = produto()
    do_vermelho = "OK: a esteira recusou o teste vermelho plantado"
    sem_leitura("a abertura da própria 2: FALTA, sem o OK do teste vermelho", raiz, "camada-2", ".delta-11/quadro/camada-2/abertura.md",
                [nao_abriu(".delta-11/quadro/camada-2/abertura.md")], (do_vermelho,))
    (raiz / ".delta-11/esteira/shield-2026-11-27-151200-001.log").unlink()
    escrever(raiz, ".delta-11/esteira/shield-2026-11-27-161200-001.log", "RECUSOU: teste vermelho: FAILED\n")  # da Camada 3
    sem_vermelho = "FALTA: nenhum relato desta camada mostra a esteira recusando o teste vermelho plantado."
    linhas = conferencia.conferir(raiz, "camada-2")
    resultados.append(("com a abertura da 3 legível, o teste vermelho dela não conta para a 2", sem_vermelho in linhas, "\n".join(linhas)))
    for alvo in ("camada-3/abertura.md", "camada-3"):
        sem_leitura(f"{alvo}, ao conferir a 2: FALTA, sem o OK do teste vermelho", raiz, "camada-2", f".delta-11/quadro/{alvo}",
                    [nao_abriu(".delta-11/quadro/camada-3/abertura.md")], (do_vermelho,))
    escrever(raiz, ".delta-11/quadro/camada-3/abertura.md", "# Abertura\n")
    escrever(raiz, ".delta-11/quadro/camada-3/quadro.md", "| a | b | 2026-11-27 16:00 | 2026-11-27 16:06 | feito |\n")
    sem_leitura("o quadro.md da 3, de onde sai a data quando a abertura não a traz", raiz, "camada-2", ".delta-11/quadro/camada-3/quadro.md",
                [nao_abriu(".delta-11/quadro/camada-3/quadro.md")], (do_vermelho,))
    escrever(raiz, ".delta-11/quadro/camada-3/abertura.md", "# Abertura\n\nAberta: 2026-11-27 16:00.\n")
    with leitura_negada(raiz / ".delta-11/quadro/camada-3/quadro.md"):
        linhas = conferencia.conferir(raiz, "camada-2")
    resultados.append(("com a data na abertura da 3, o quadro.md dela não se procura", not any("não consegui abrir" in l for l in linhas), "\n".join(linhas)))
    shutil.rmtree(raiz / ".delta-11/quadro/camada-3")
    linhas = conferencia.conferir(raiz, "camada-2")
    resultados.append(("camada seguinte que não existe não vira FALTA, e o teste vermelho conta", any(l.startswith(do_vermelho) for l in linhas)
                       and not any("não consegui abrir" in l for l in linhas), "\n".join(linhas)))

    # ---- o resto do que a conferência lê: cada arquivo sem leitura é uma FALTA com o nome dele, e as outras linhas continuam
    (base / "laudo" / "resto").mkdir()
    raiz = produto_com_tela(base / "laudo" / "resto", "fechado")
    ficha = {"nome": "Encomendas", "implementacao": "real", "chave": None, "assuntos_de_seguranca": [], "telas": []}
    escrever(raiz, "src/encomendas/manifesto-da-funcionalidade.json", json.dumps(ficha))
    escrever(raiz, "src/clientes/manifesto-da-funcionalidade.json", json.dumps({**ficha, "nome": "Clientes"}))
    escrever(raiz, ".delta-11/quadro/camada-2/abertura.md", "# Abertura\n\nAberta: 2026-12-02 10:00. Tamanho: pequeno.\n\n- Dinheiro: não\n")
    escrever(raiz, ".delta-11/motor/valores.json", json.dumps({"valores": {"palavras_por_pagina": [500, "palavras"], "luz_max": [900, "palavras"],
             "regras_produto_max": [900, "palavras"], "licoes_max": [900, "palavras"], "estado_max": [900, "tokens"], "aviso_max": [9, "linhas"],
             "produto_max": [900, "tokens"], "sinais_medio_max": [3, "sinais"]}, "palavras_proibidas": ["backlog"]}))
    escrever(raiz, ".delta-11/motor/modelos/tamanho.md", "| Regras | Até `regras_pequeno_max` (20 palavras): x |\n\n| Sinal | Sim quando |\n|---|---|\n| Dinheiro | cobra |\n")
    escrever(raiz, ".delta-11/motor/modelos/linha.md", "# Linha\n")
    escrever(raiz, ".delta-11/regras/regras.md", "uma regra curta\n")
    escrever(raiz, ".delta-11/regras/enderecos.txt", "front src/\n")
    escrever(raiz, "src/telas/Ajuda.TSX", "export const ajuda = 1\n")
    escrever(raiz, ".delta-11/licoes.md", "uma lição\n")
    escrever(raiz, ".delta-11/estado/camada-2.md", "Decidido não fazer. Critério. Documentador.\n")
    git(raiz, "add", "-A")
    git(raiz, "commit", "-q", "-m", "o resto")
    linhas = conferencia.conferir(raiz, "camada-2")
    das_pecas, das_fichas = "OK: nenhuma peça crua do navegador no produto", "OK: 2 funcionalidade(s) com o manifesto completo."
    sem_depois = "OK: nenhuma palavra de deixar para depois no quadro, nas linhas, no selo nem no arquivo de estado."
    dos_sinais = "OK: o tamanho declarado (pequeno) cobre os sinais na abertura (0 com \"sim\")."
    das_licoes, das_regras = "OK: as lições do produto com 2 palavras (limite `licoes_max`: 900).", "OK: as regras do produto com 3 palavras"
    resultados.append(("com tudo legível, nenhum \"não consegui abrir\", e saem as linhas que os casos abaixo procuram",
                       not any("não consegui abrir" in l for l in linhas) and all(any(l.startswith(e) for l in linhas) for e in
                       (das_pecas, das_fichas, sem_depois, das_licoes, das_regras, "OK: a Luz com", "OK: a barra de rolagem")), "\n".join(linhas)))
    sem_sinais = ("INFORMA: sem a tabela dos sinais", "INFORMA: sem .delta-11/motor", "INFORMA: .delta-11/motor")  # o que não se abriu não está em falta
    for alvo, ficam, somem in (
            (".delta-11/luz.md", [das_licoes, sem_depois, das_fichas, dos_sinais], ("OK: a Luz com", "FALTA: a Luz com")),
            (".delta-11/regras/regras.md", [das_licoes, sem_depois, das_fichas], (das_regras, "OK: regras do produto", "INFORMA: regras do produto")),
            (".delta-11/regras/enderecos.txt", [das_licoes, sem_depois, das_fichas], ("FALTA: .delta-11/regras/enderecos.txt",)),
            (".delta-11/regras", [das_licoes, sem_depois, das_fichas], (das_regras, "FALTA: .delta-11/regras/enderecos.txt", "OK: regras do produto")),
            (".delta-11/motor/modelos/tamanho.md", [das_licoes, sem_depois, das_fichas], (sem_sinais,)),
            (".delta-11/motor/modelos/linha.md", [das_licoes, sem_depois, das_fichas], ()),
            (".delta-11/motor/valores.json", [das_fichas], ("OK: a Luz com", "INFORMA: sem .delta-11/motor/valores.json", sem_sinais)),
            (".delta-11/licoes.md", [sem_depois, das_fichas], ("OK: as lições",)),
            (".delta-11/estado/camada-2.md", [das_licoes, das_fichas], (sem_depois, "FALTA: o arquivo de estado sem", "OK: o arquivo de estado")),
            ("src/encomendas/manifesto-da-funcionalidade.json", [das_licoes, sem_depois], ("OK: 1 funcionalidade", das_fichas)),
            ("src/telas/Telas.tsx", [das_licoes, das_fichas], (das_pecas,)),
            ("src/telas/Ajuda.TSX", [das_licoes, das_fichas], (das_pecas,)),
            ("src/aparencia/tema.css", [das_licoes, das_fichas], (das_pecas, "FALTA: a barra de rolagem"))):
        sem_leitura(f"{alvo}: FALTA com o nome, e as outras linhas continuam", raiz, "camada-2", alvo,
                    [nao_abriu(alvo), "OK: a abertura existe.", *ficam], somem)
    sem_leitura("a pasta de uma funcionalidade: FALTA, e não \"uma só, completa\"", raiz, "camada-2", "src/encomendas",
                [nao_abriu("src/encomendas/manifesto-da-funcionalidade.json")], ("OK: 1 funcionalidade", das_fichas))
    sem_leitura("a pasta dos modelos do motor", raiz, "camada-2", ".delta-11/motor/modelos", [nao_abriu(".delta-11/motor/modelos/tamanho.md"), das_licoes],
                sem_sinais)
    sem_leitura("a pasta motor/: o valores.json é dito", raiz, "camada-2", ".delta-11/motor", [nao_abriu(".delta-11/motor/valores.json"), das_fichas],
                sem_sinais)
    escrever(raiz, ".delta-11/quadro/camada-2-r1/abertura.md", "# Abertura\n\nAberta: 2026-12-03 09:00. Tamanho: pequeno.\n")
    sem_leitura("o estado da Camada 2, na 2 reaberta", raiz, "camada-2-r1", ".delta-11/estado/camada-2.md", [nao_abriu(".delta-11/estado/camada-2.md")])
    shutil.rmtree(raiz / ".delta-11/quadro/camada-2-r1")
    linhas = conferencia.conferir(raiz, "camada-3")
    resultados.append(("arquivo de estado que ainda não há não tira o OK do sem depois", sem_depois in linhas, "\n".join(linhas)))
    escrever(raiz, ".delta-11/quadro/pedido-ajuste/abertura.md", "# Abertura\n\nAberta: 2026-12-03 10:00. Tamanho: pequeno.\n")
    for alvo in (".delta-11/luz.md", "tests/telas.json"):  # no pedido do dono a Experiência não se confere, e o arquivo sem leitura se diz do mesmo jeito
        sem_leitura(f"{alvo}, no pedido do dono", raiz, "pedido-ajuste", alvo, [nao_abriu(alvo), das_licoes])

    # o disco que falha no meio da leitura não diz o nome do arquivo: a FALTA diz, conta o que houve, sai uma vez só, e as outras linhas continuam
    ler_de_verdade = Path.read_text
    for alvo, somem in ((".delta-11/luz.md", ("OK: a Luz com",)), (".delta-11/quadro/camada-2/abertura.md", ("OK: a abertura existe.",)),
                        (".delta-11/quadro/camada-3/abertura.md", ()), ("src/telas/Telas.tsx", (das_pecas,)),
                        ("src/aparencia/tema.css", (das_pecas, "FALTA: a barra de rolagem")),
                        ("src/encomendas/manifesto-da-funcionalidade.json", ("OK: 1 funcionalidade", das_fichas))):
        def disco_falho(caminho: Path, *args, **opcoes) -> str:
            if caminho == raiz / alvo:
                raise OSError(5, "o disco falhou")
            return ler_de_verdade(caminho, *args, **opcoes)

        Path.read_text = disco_falho
        try:
            linhas = conferencia.conferir(raiz, "camada-2")
        except (OSError, TypeError) as erro:
            linhas = [f"traceback: {type(erro).__name__}: {erro}"]
        finally:
            Path.read_text = ler_de_verdade
        resultados.append((f"o disco falha ao ler {alvo}: FALTA com o nome e o que houve, uma vez só", das_licoes in linhas
                           and [l for l in linhas if "não consegui abrir" in l] == [f"FALTA: não consegui abrir {alvo} (OSError): o disco falhou."]
                           and not any(l.startswith(somem) for l in linhas if somem), "\n".join(linhas)))

    # sem o programa git, o conselho é do git, e não da permissão de ler
    (base / "laudo" / "sem-programas").mkdir()
    feito = subprocess.run([sys.executable, "-I", "-B", str(CONFERENCIA), "camada-2"], cwd=raiz, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env={**os.environ, "PATH": str(base / "laudo" / "sem-programas")})
    resultados.append(("sem o programa git: FALTA que manda instalá-lo, sem falar de permissão", feito.returncode == 1 and not feito.stderr
                       and feito.stdout.splitlines() == ["FALTA: não consegui rodar o programa git (FileNotFoundError): confira se ele está instalado neste "
                                                         "computador."], feito.stdout + feito.stderr))

    # o território dentro de uma pasta fechada: a pasta sai em FALTA, não se diz que ele não tem arquivo, e as outras linhas continuam
    escrever(raiz, ".delta-11/regras/enderecos.txt", "front src/telas/\nback api/\n")
    sem_leitura("a pasta de um território", raiz, "camada-2", "src",
                [nao_abriu("src"), "INFORMA: 2 territórios declarados em enderecos.txt; ainda sem arquivo: back api/; não deu para olhar: front src/telas/.",
                 das_licoes, sem_depois], olhar=False)
    if os.name != "nt":  # no Windows, o nome comprido demais é "não há"
        comprido = "src/" + "a" * 300
        escrever(raiz, ".delta-11/regras/enderecos.txt", f"front {comprido}\n")
        linhas = conferencia.conferir(raiz, "camada-2")
        ditas = [l for l in linhas if "não consegui abrir" in l]
        resultados.append(("território com nome comprido demais: a FALTA diz o endereço escrito, e não uma pasta que se abre",
                           len(ditas) == 1 and ditas[0].startswith(f"FALTA: não consegui abrir {comprido} (OSError): ") and "permissão" not in ditas[0], "\n".join(linhas)))
    escrever(raiz, ".delta-11/regras/enderecos.txt", "front src/\n")

    # a pasta de uma camada que não se abre, mesmo longe da que se confere
    sem_leitura("a pasta da Camada 3, ao conferir a 1", raiz, "camada-1", ".delta-11/quadro/camada-3", [nao_abriu(".delta-11/quadro/camada-3")])
    sem_leitura("a pasta da Camada 3 que se lista e não se deixa olhar por dentro", raiz, "camada-1", ".delta-11/quadro/camada-3",
                [nao_abriu(".delta-11/quadro/camada-3")], modo=0o600)

    valores = (raiz / ".delta-11/motor/valores.json").read_text(encoding="utf-8")
    for texto in ("{", "{}"):
        escrever(raiz, ".delta-11/motor/valores.json", texto)
        linhas = conferencia.conferir(raiz, "camada-2")
        resultados.append((f"valores.json que se abre e não traz os valores ({texto}): INFORMA, sem dizer que ele não há",
                           not any(l.startswith("INFORMA: sem .delta-11/motor/valores.json") for l in linhas)
                           and any(l.startswith("INFORMA: .delta-11/motor/valores.json não traz os valores") for l in linhas), "\n".join(linhas)))
        resultados.append((f"valores.json que se abre e não traz os valores ({texto}): os sinais dizem o que falta nele", ("INFORMA: .delta-11/motor/valores.json "
                           "não traz `sinais_medio_max` (rode o instalador com --atualizar): os sinais do tamanho não foram conferidos.") in linhas, "\n".join(linhas)))
    escrever(raiz, ".delta-11/motor/valores.json", valores)
    modelo_do_tamanho = (raiz / ".delta-11/motor/modelos/tamanho.md").read_text(encoding="utf-8")
    for conteudo, o_que_ha in (("| Regras | sem tabela |\n", ".delta-11/motor/modelos/tamanho.md não traz a tabela dos sinais"),
                               (None, "sem .delta-11/motor/modelos/tamanho.md")):
        (raiz / ".delta-11/motor/modelos/tamanho.md").unlink()
        if conteudo:
            escrever(raiz, ".delta-11/motor/modelos/tamanho.md", conteudo)
        linhas = conferencia.conferir(raiz, "camada-2")
        resultados.append((f"os sinais do tamanho: {o_que_ha}", f"INFORMA: {o_que_ha} (rode o instalador com --atualizar): os sinais do tamanho não foram "
                           "conferidos." in linhas, "\n".join(linhas)))
        escrever(raiz, ".delta-11/motor/modelos/tamanho.md", modelo_do_tamanho)

    # ---- o caderno de emendas: o selo que não se abre só interessa na camada que uma emenda com o sim espera, e não esconde a falta de outra
    def emenda(camada: int, sim: str = "2026-12-25 10:30") -> str:
        nome = f"2026-12-25-na-{camada}.md"
        escrever(raiz, f".delta-11/luz/emendas/{nome}", f"Data: 2026-12-25\nAcrescenta: exportar\nSim do dono: {sim}\nSituação: aberta\n"
                 f"Camada mais baixa atingida: {camada}\n")
        return nome

    na_2 = ("FALTA: emenda aberta de camada já selada, sem quadro aberto para ela: 2026-12-25-na-2.md (Camada 2): se só troca palavras, nada reabre: o "
            "ATLAS troca a Luz e a marca `Situação: feita`; se há o que construir, o CRONOS reabre a camada; se já foi construída, o ATLAS a marca "
            "`Situação: feita`.")
    do_sim = "INFORMA: emenda à espera do sim do dono: {}. Até o sim, nada se constrói nem se troca por ela."
    selo_da_3 = ".delta-11/quadro/camada-3/selo.md"
    for camada in (2, 3):
        escrever(raiz, f".delta-11/quadro/camada-{camada}/selo.md", "Decisão: SELADO\n")
    emenda(2)
    sem_leitura("emenda com o sim na 2, o selo da 3, que ninguém espera", raiz, "camada-1", selo_da_3, [na_2], (nao_abriu(selo_da_3),))
    emenda(3)
    sem_leitura("emendas com o sim na 2 e na 3, o selo da 3: a falta da 2 continua", raiz, "camada-1", selo_da_3, [nao_abriu(selo_da_3), na_2])
    sem_leitura("emendas com o sim na 2 e na 3, a pasta da 3: a falta da 2 continua", raiz, "camada-1", ".delta-11/quadro/camada-3",
                [nao_abriu(".delta-11/quadro/camada-3"), na_2], olhar=False)
    na_3, selo_da_2 = na_2.replace("na-2.md (Camada 2)", "na-3.md (Camada 3)"), ".delta-11/quadro/camada-2/selo.md"
    sem_leitura("emendas com o sim na 2 e na 3, o selo da 2: a falta da 3, que vem depois, continua", raiz, "camada-1", selo_da_2, [nao_abriu(selo_da_2), na_3])
    (raiz / ".delta-11/luz/emendas/2026-12-25-na-2.md").unlink()
    sem_leitura("emenda com o sim na 3, o selo da 3", raiz, "camada-1", selo_da_3, [nao_abriu(selo_da_3)], ("FALTA: emenda aberta de camada",))
    for camada, qual in ((3, "da camada dela"), (2, "de outra camada")):
        shutil.rmtree(raiz / ".delta-11/luz/emendas")
        nome = emenda(camada, sim="")
        sem_leitura(f"emenda à espera do sim, o selo {qual}: nada se diz dele", raiz, "camada-1", selo_da_3, [do_sim.format(nome)], (nao_abriu(selo_da_3),))
    emenda(2)
    reaberta = ".delta-11/quadro/camada-2-r1"
    escrever(raiz, f"{reaberta}/abertura.md", "# abertura\n")
    sem_leitura("emenda com o sim na 2 selada, a pasta da 2 reaberta: não se sabe se há quadro para ela, e a emenda não é acusada", raiz, "camada-1", reaberta,
                [nao_abriu(reaberta)], ("FALTA: emenda aberta de camada",), olhar=False)
    shutil.rmtree(raiz / reaberta)

    # ---- o motor pela metade ao lado da conferência: a FALTA manda atualizar e diz a peça, e as outras linhas continuam
    meio = base / "laudo" / "motor-pela-metade"
    shutil.copytree(CONFERENCIA.parent, meio, ignore=shutil.ignore_patterns("__pycache__", "vivos"))

    def rodar_pela_metade(quadro: str = "camada-1"):
        if quadro == "camada-6":  # o quadro da 6 só existe enquanto ela roda
            escrever(raiz, ".delta-11/quadro/camada-6/abertura.md", "# abertura\n")
        try:
            return subprocess.run([sys.executable, "-I", "-B", str(meio / "conferencia.py"), quadro], cwd=raiz, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=300)
        finally:
            shutil.rmtree(raiz / ".delta-11/quadro/camada-6", ignore_errors=True)

    inteira = rodar_pela_metade().stdout.splitlines()
    for peca in ("laudo.py", "registro_de_cronos.py", "motor.py"):
        original = (meio / peca).read_bytes()
        for como, conteudo in (("ausente", None), ("quebrada", b"def quebrada(:\n"), ("com byte nulo", b"x = 1\n\0\n")):
            (meio / peca).unlink()
            if conteudo is not None:
                (meio / peca).write_bytes(conteudo)
            feito = rodar_pela_metade()
            linhas = feito.stdout.splitlines()
            faltou = [l for l in linhas if l.startswith(f"FALTA: a peça {peca} do motor do Delta-11 não carregou (") and "rode o instalador com --atualizar" in l]
            do_caderno = ("OK: a Luz com", na_2)
            resultados.append((f"motor pela metade, {peca} {como}: uma FALTA que manda atualizar, e as outras linhas continuam", feito.returncode == 1
                               and not feito.stderr and len(faltou) == 1 and na_2 in inteira and any(l.startswith("OK: a Luz com") for l in inteira)
                               and [l for l in linhas if l not in faltou] == [l for l in inteira if not l.startswith(do_caderno)],
                               feito.stdout + feito.stderr))
            feito = rodar_pela_metade("camada-6")  # na 6, a peça que duas etapas pedem sai uma vez só
            da_peca = [l for l in feito.stdout.splitlines() if peca in l]
            resultados.append((f"motor pela metade, {peca} {como}, na Camada 6: uma FALTA só por peça", feito.returncode == 1 and not feito.stderr
                               and len(da_peca) == 1 and da_peca[0].startswith(f"FALTA: a peça {peca} do motor do Delta-11 não carregou ("),
                               feito.stdout + feito.stderr))
            (meio / peca).write_bytes(original)
    original = (meio / "laudo.py").read_bytes()
    (meio / "laudo.py").write_bytes(b"x = 1\n\0\n")
    (meio / "a-peca-vizinha.py").write_bytes(b"x = 1\n")  # vem antes na ordem do nome
    if da_permissao:
        with fechado(meio / "a-peca-vizinha.py"):
            feito = rodar_pela_metade()
        resultados.append(("motor pela metade, laudo.py com byte nulo e um programa vizinho fechado: a peça sai pelo nome", feito.returncode == 1 and not feito.stderr
                           and "FALTA: a peça laudo.py do motor do Delta-11 não carregou (" in feito.stdout, feito.stdout + feito.stderr))
        (meio / "laudo.py").write_bytes(original)
        with fechado(meio / "laudo.py"):
            feito = rodar_pela_metade("camada-6")
        da_peca = [l for l in feito.stdout.splitlines() if "laudo.py" in l]
        resultados.append(("motor pela metade, laudo.py fechado, na Camada 6: uma FALTA só, com o conselho da permissão", feito.returncode == 1 and not feito.stderr
                           and len(da_peca) == 1 and "não consegui abrir" in da_peca[0] and "permissão de ler ali." in da_peca[0], feito.stdout + feito.stderr))
    (meio / "laudo.py").write_bytes(original)
    (meio / "a-peca-vizinha.py").unlink()
    ler_os_bytes = Path.read_bytes
    def vizinha_fechada(caminho: Path) -> bytes:
        if caminho.name == "caixa-do-produto.py":
            raise PermissionError(13, "negado", str(caminho))
        return ler_os_bytes(caminho)

    Path.read_bytes = vizinha_fechada
    try:
        linha = conferencia.motor_pela_metade(SyntaxError("source code string cannot contain null bytes"))
    except OSError as erro:
        linha = f"traceback: {type(erro).__name__}: {erro}"
    finally:
        Path.read_bytes = ler_os_bytes
    resultados.append(("programa com byte nulo e um vizinho fechado (trocada): a rede não cai", linha.startswith("FALTA: uma peça do motor"), linha))
    for texto in ("embedded null byte", "stat: embedded null character in path"):
        try:
            linha = conferencia.motor_pela_metade(ValueError(texto))
        except ValueError as erro:
            linha = f"subiu: {erro}"
        resultados.append((f"o byte nulo num caminho ({texto}) não é peça quebrada: o erro sobe", linha == f"subiu: {texto}", linha))
    for defeito in ("RuntimeError", "ValueError"):
        original = (meio / "laudo.py").read_bytes()
        (meio / "laudo.py").write_text(f"raise {defeito}('outro defeito')\n", encoding="utf-8")
        feito = rodar_pela_metade()
        resultados.append((f"um defeito de outra natureza no motor ({defeito}) não passa calado nem vira peça que falta", feito.returncode != 0
                           and f"{defeito}: outro defeito" in feito.stderr and "não carregou" not in feito.stdout, feito.stdout + feito.stderr))
        (meio / "laudo.py").write_bytes(original)
    shutil.rmtree(raiz / ".delta-11/luz/emendas")
    for camada in (2, 3):
        (raiz / f".delta-11/quadro/camada-{camada}/selo.md").unlink()

    # ---- a página que só um arquivo de código ou de configuração cita: sem ler quem a cita, não se diz que não há peça crua
    (base / "laudo" / "paginas").mkdir()
    com_paginas = produto_com_tela(base / "laudo" / "paginas", "com-paginas")
    escrever(com_paginas, "site/index.html", "<p>oi</p>\n")
    escrever(com_paginas, "velha.html", "<select><option>a</option></select>\n")
    for quem_cita in ("roteador.mjs", "roteador.cjs", "roteador.mts", "paginas.json", "site/Menu.vue"):
        escrever(com_paginas, quem_cita, "['velha.html']\n")
        git(com_paginas, "add", "-A")
        crua = [l for l in conferencia.conferir(com_paginas, "camada-2") if l.startswith("FALTA: peça crua do navegador no produto (1") and "velha.html:1" in l]
        sem_leitura(f"{quem_cita}, que cita uma página com peça crua", com_paginas, "camada-2", quem_cita, [nao_abriu(quem_cita), "OK: a abertura existe."],
                    (das_pecas,))
        resultados.append((f"com {quem_cita} legível, a peça crua da página citada é vista", len(crua) == 1, "\n".join(crua)))
        (com_paginas / quem_cita).unlink()
    escrever(com_paginas, "site/index.html", "<a href=\"meio.htm\">meio</a>\n")
    escrever(com_paginas, "site/meio.htm", "<a href=\"../velha.html\">velha</a>\n")
    git(com_paginas, "add", "-A")
    sem_leitura("a página .htm que leva a uma página com peça crua", com_paginas, "camada-2", "site/meio.htm", [nao_abriu("site/meio.htm")], (das_pecas,))
    # a página que só se alcança por dentro de uma pasta fechada, e por uma página que não é do produto mas que a conferência lê
    for por_onde, alvo in (("antigas/meio.htm", "antigas"), ("uploads/nota.html", "uploads/nota.html")):
        escrever(com_paginas, "site/index.html", f"<a href=\"../{por_onde}\">meio</a>\n")
        escrever(com_paginas, por_onde, "<a href=\"../velha.html\">velha</a>\n")
        git(com_paginas, "add", "-A")
        sem_leitura(f"{alvo}, por onde se chega a uma página com peça crua", com_paginas, "camada-2", alvo, [nao_abriu(por_onde)], (das_pecas,), olhar=False)
    # o endereço para dentro de uma pasta fechada, com e sem arquivo dela no git: a pasta sai pelo nome
    escrever(com_paginas, "site/index.html", "<a href=\"../uploads/nota.html\">nota</a>\n")
    for no_git in (True, False):
        git(com_paginas, *(("add", "-A") if no_git else ("rm", "-q", "--cached", "uploads/nota.html")))
        sem_leitura(f"uploads/, {'com' if no_git else 'sem'} arquivo dela no git, por onde se chega a uma página com peça crua", com_paginas, "camada-2", "uploads",
                    [nao_abriu("uploads"), "OK: a abertura existe."], (das_pecas,), olhar=False)
    # a página solta, sem saber se a pasta fechada a serve, não é acusada
    escrever(com_paginas, "site/index.html", "<p>oi</p>\n")
    git(com_paginas, "add", "-A")
    sem_leitura("a pasta site/, com uma página solta que tem peça crua", com_paginas, "camada-2", "site", [nao_abriu("site"), "OK: a abertura existe."],
                (das_pecas, "FALTA: peça crua"), olhar=False)
    # a pasta que deixa abrir o que está nela, mas não deixa listar: as páginas soltas dela não se sabem
    (com_paginas / "velha.html").rename(com_paginas / "site/velha.html")
    (com_paginas / "site/index.html").unlink()
    git(com_paginas, "add", "-A")
    sem_leitura("a pasta site/ que não se deixa listar, com uma página solta que tem peça crua", com_paginas, "camada-2", "site",
                [nao_abriu("site"), "OK: a abertura existe."], (das_pecas, "FALTA: peça crua"), modo=0o311)
    (com_paginas / "site/velha.html").rename(com_paginas / "velha.html")
    escrever(com_paginas, "site/index.html", "<p>oi</p>\n")
    git(com_paginas, "add", "-A")
    # a marca `data-tela` que pode estar na pasta fechada não é acusada de faltar
    for alvo in ("src", "src/telas"):
        sem_leitura(f"a pasta {alvo}/, onde estão as marcas das telas", com_paginas, "camada-2", alvo, [nao_abriu(alvo), "OK: a abertura existe."],
                    ("FALTA: telas do fluxo sem a marca",), olhar=False)
    # a mesma pasta fechada numa direção da Camada 1: a pasta sai pelo nome, e a direção não é acusada de não ter tela marcada
    da_direcao = ".delta-11/luz/amostras/clara/src"
    for alvo in (da_direcao, f"{da_direcao}/telas"):
        sem_leitura(f"a pasta {alvo}/, onde estão as marcas das telas da direção", com_paginas, "camada-1", alvo, [nao_abriu(alvo), "OK: a abertura existe."],
                    ("FALTA: a direção clara sem nenhuma tela marcada",), olhar=False)
    # as peças baixadas (`node_modules`) não têm tela do produto: fechadas, não viram FALTA
    escrever(com_paginas, ".git/info/exclude", "node_modules/\n")
    escrever(com_paginas, "src/node_modules/peca/index.js", "x\n")
    sem_leitura("a pasta src/node_modules/, que não tem tela do produto", com_paginas, "camada-2", "src/node_modules",
                ["OK: as 2 tela(s) do fluxo estão marcadas no código do produto."], ("FALTA: não consegui abrir src",), olhar=False)
    shutil.rmtree(com_paginas / "src/node_modules")
    # as páginas servidas se procuram uma vez só por conferência
    procurar, vezes = conferencia.paginas_servidas, []
    conferencia.paginas_servidas = lambda *args, **opcoes: vezes.append(1) or procurar(*args, **opcoes)
    try:
        conferencia.conferir(com_paginas, "camada-2")
    finally:
        conferencia.paginas_servidas = procurar
    resultados.append(("as páginas servidas se procuram uma vez só por conferência", len(vezes) == 1, f"{len(vezes)} vez(es)"))
    # a página ligada por `../`, por outra caixa das letras ou por um atalho é a mesma que o git diz
    def crua_da_velha(nome: str, certo_se: bool = True) -> None:
        git(com_paginas, "add", "-A")
        linhas = conferencia.conferir(com_paginas, "camada-2")
        crua = [l for l in linhas if l.startswith("FALTA: peça crua do navegador no produto (1") and "velha.html:1" in l]
        resultados.append((nome, (len(crua) == 1 and not any(l.startswith(das_pecas) for l in linhas)) is certo_se, "\n".join(linhas)))

    for endereco in ("../velha.html", "./../site/../velha.html"):
        escrever(com_paginas, "site/index.html", f"<a href=\"{endereco}\">velha</a>\n")
        crua_da_velha(f"a página ligada por {endereco} é servida: a peça crua dela é vista")
    escrever(com_paginas, "site/index.html", "<a href=\"../VELHA.html\">velha</a>\n")
    crua_da_velha("a página ligada com outra caixa das letras conta onde o sistema a abre", (com_paginas / "VELHA.html").is_file())
    try:
        (com_paginas / "atalho.html").symlink_to(com_paginas / "velha.html")
    except OSError:
        resultados.append(("pulado neste sistema: sem permissão de criar atalho — a página ligada por um atalho", True, ""))
    else:
        escrever(com_paginas, ".git/info/exclude", "atalho.html\n")  # o git não o tem: a peça crua só aparece pelo arquivo a que ele leva
        escrever(com_paginas, "site/index.html", "<a href=\"../atalho.html\">velha</a>\n")
        crua_da_velha("a página ligada por um atalho para ela é servida")
        (com_paginas / "atalho.html").unlink()
    escrever(com_paginas.parent, "fora.html", "<a href=\"com-paginas/velha.html\">velha</a>\n")
    escrever(com_paginas, "site/index.html", "<a href=\"../../fora.html\">fora</a>\n")
    crua_da_velha("o endereço que sai da pasta do produto continua recusado", False)
    # nem o que não se abre fora do produto é assunto dele, nem o atalho de dentro que leva para fora conta
    escrever(com_paginas.parent, "fechada-de-fora/nota.html", "<p>nota</p>\n")
    escrever(com_paginas, "site/index.html", "<a href=\"../../fechada-de-fora/nota.html\">fora</a>\n")
    if da_permissao:
        with fechado(com_paginas.parent / "fechada-de-fora"):
            linhas = conferencia.conferir(com_paginas, "camada-2")
        resultados.append(("a pasta fechada fora do produto não é olhada", not any("fechada-de-fora" in l for l in linhas) and "OK: a abertura existe." in linhas,
                           "\n".join(linhas)))
    escrever(com_paginas.parent, "de-fora.html", "<a href=\"./velha.html\">velha</a>\n")
    try:
        (com_paginas / "atalho.html").symlink_to(com_paginas.parent / "de-fora.html")
    except OSError:
        resultados.append(("pulado neste sistema: sem permissão de criar atalho — o atalho que leva para fora do produto", True, ""))
    else:
        escrever(com_paginas, "site/index.html", "<a href=\"../atalho.html\">fora</a>\n")
        crua_da_velha("o atalho que leva para fora da pasta do produto continua recusado", False)
        (com_paginas / "atalho.html").unlink()
    escrever(com_paginas, "site/index.html", f"<a href=\"../{'a' * 300}.html\">nada</a><a href=\"../a%00b.html\">nada</a>\n")
    git(com_paginas, "add", "-A")
    linhas = conferencia.conferir(com_paginas, "camada-2")
    resultados.append(("o link de nome comprido demais, ou com byte nulo, leva a uma página que não há: nenhuma FALTA de abrir",
                       not any("não consegui abrir" in l for l in linhas) and any(l.startswith(das_pecas) for l in linhas), "\n".join(linhas)))
    sem_leitura("a pasta src/: só se cita o que existe", com_paginas, "camada-2", "src", [nao_abriu("src/telas/Telas.tsx")],
                (das_pecas, "FALTA: não consegui abrir src/inicio.html", "FALTA: não consegui abrir src/index.html"), olhar=False)

    # ---- o estilo que não se abre: a direção e o produto não são aprovados nem acusados pelas fontes, e a FALTA diz o nome uma vez só
    (base / "laudo" / "estilos").mkdir()
    com_estilos = produto_com_tela(base / "laudo" / "estilos", "com-estilos")
    clara = ".delta-11/luz/amostras/clara"
    escrever(com_estilos, f"{clara}/src/letras.css", "@import url('https://fonts.googleapis.com/css2?family=Fraunces&family=Manrope');\n")
    escrever(com_estilos, f"{clara}/src/corpo.css", "body { font-family: Manrope }\n")
    escrever(com_estilos, f"{clara}/index.html", "<link rel=\"stylesheet\" href=\"src/letras.css\"><link rel=\"stylesheet\" href=\"src/corpo.css\">\n")
    tirar_as_fotos(com_estilos, "clara")
    prontas, soltas = "OK: 3 direção(ões) prontas", ("FALTA: a direção clara pede fontes", "FALTA: a direção clara não carrega as fontes")
    linhas = conferencia.conferir(com_estilos, "camada-1")
    resultados.append(("com os estilos legíveis, as três direções estão prontas", any(l.startswith(prontas) for l in linhas), "\n".join(linhas)))
    for alvo in (f"{clara}/src/letras.css", f"{clara}/src/corpo.css"):
        sem_leitura(f"{alvo}, na Camada 1", com_estilos, "camada-1", alvo, [nao_abriu(alvo), "OK: a abertura existe."], (prontas, *soltas))
    escrever(com_estilos, "index.html", "<link rel=\"stylesheet\" href=\"src/letras.css\"><link rel=\"stylesheet\" href=\"src/corpo.css\">\n")
    escrever(com_estilos, "src/letras.css", "@import url('https://fonts.googleapis.com/css2?family=Lora');\n")
    escrever(com_estilos, "src/corpo.css", "body { font-family: Lora }\n")
    git(com_estilos, "add", "-A")
    sem_leitura("o estilo do produto, na Camada 2", com_estilos, "camada-2", "src/letras.css", [nao_abriu("src/letras.css"), "OK: a abertura existe."],
                ("FALTA: o produto pede fontes",))
    for alvo in ("src/letras.css", "src/corpo.css"):  # na Camada 1, a cara do produto que já existe
        sem_leitura(f"{alvo}, do produto que já existe, na Camada 1", com_estilos, "camada-1", alvo, [nao_abriu(alvo), "OK: a abertura existe."], (prontas,))

    # o arquivo que a conferência não procura não vira FALTA por estar fechado
    (base / "laudo" / "sem-tela").mkdir()
    sem_tela = produto_com_tela(base / "laudo" / "sem-tela", "terminal")
    escrever(sem_tela, ".delta-11/luz.md", "6. O tipo e o prazo: programa de terminal\n")
    escrever(raiz, "vendor/peca/manifesto-da-funcionalidade.json", "{}")
    escrever(raiz, ".exemplos/peca/manifesto-da-funcionalidade.json", "{}")
    escrever(raiz, "tests/apoio.ts", "export const apoio = 1\n")
    escrever(raiz, "pecas.js", "export const peca = 1\n")
    escrever(raiz, "roteador.mjs", "export default []\n")
    git(raiz, "add", "-A", "-f")
    git(raiz, "commit", "-q", "-m", "o que não se procura")
    for motivo, onde, quadro, alvo in (
            ("ficha numa pasta fora do código do produto", raiz, "camada-2", "vendor/peca/manifesto-da-funcionalidade.json"),
            ("ficha numa pasta escondida", raiz, "camada-2", ".exemplos/peca/manifesto-da-funcionalidade.json"),
            ("apoio dos testes", raiz, "camada-2", "tests/apoio.ts"),
            ("configuração, num produto sem página .html", raiz, "camada-2", "roteador.mjs"),
            ("tela, na Camada 1", raiz, "camada-1", "src/telas/Telas.tsx"),
            ("código de um produto sem tela", sem_tela, "camada-2", "src/telas/Telas.tsx")):
        with leitura_negada(onde / alvo):
            linhas = conferencia.conferir(onde, quadro)
        resultados.append((f"sem leitura, {motivo}: não vira FALTA de abrir", not any("não consegui abrir" in l for l in linhas), "\n".join(linhas)))
    (raiz / "pecas.js").unlink()
    (raiz / "pecas.js").mkdir()
    linhas = conferencia.conferir(raiz, "camada-2")
    resultados.append(("pasta com nome de tela no git não é \"não consegui abrir\"", not any("não consegui abrir" in l for l in linhas), "\n".join(linhas)))
    (raiz / "pecas.js").rmdir()

    (raiz / ".delta-11/motor/valores.json").rename(raiz / ".delta-11/motor/guardado.json")
    linhas = conferencia.conferir(raiz, "camada-2")
    resultados.append(("valores.json que não há: segue INFORMA, sem FALTA", any(l.startswith("INFORMA: sem .delta-11/motor/valores.json") for l in linhas)
                       and not any("não consegui abrir" in l for l in linhas), "\n".join(linhas)))
    (raiz / ".delta-11/motor/guardado.json").rename(raiz / ".delta-11/motor/valores.json")
    (raiz / "src/aparencia/tema.css").unlink()
    linhas = conferencia.conferir(raiz, "camada-2")
    resultados.append(("arquivo do git que saiu da pasta não é \"não consegui abrir\"", not any("não consegui abrir" in l for l in linhas), "\n".join(linhas)))

    # ---- a última rede: o que nenhuma etapa previu, e o rascunho do estado
    def pela_entrada(programa, *argumentos: str) -> tuple[int, str]:
        dito = io.StringIO()
        with contextlib.redirect_stdout(dito):
            try:
                codigo = programa.main(list(argumentos), raiz)
            except OSError as erro:
                return 99, f"traceback: {type(erro).__name__}"
        return codigo, dito.getvalue()

    outra_conferencia = carregar_a_conferencia()

    def git_fechado(*_):
        raise PermissionError(13, "negado", str(raiz / "src" / "app.js"))

    outra_conferencia.git = git_fechado
    codigo, texto = pela_entrada(outra_conferencia, "camada-2")
    resultados.append(("um erro de leitura que nenhuma etapa previu: FALTA e código 1, nunca traceback",
                       codigo == 1 and nao_abriu("src/app.js") in texto.splitlines(), texto))
    escrever(raiz, ".delta-11/esteira/back-2026-12-02-101500-001.log", ENTREGA_QUE_ENTROU)
    escrever(raiz, ".delta-11/quadro/camada-2/linhas/selador-1.md", "SELADO\n")
    codigo, texto = pela_entrada(conferencia, "--rascunho-do-estado", "camada-2")
    resultados.append(("o rascunho com tudo legível", codigo == 0 and "- front src/" in texto and "- SELADO" in texto
                       and "- back-2026-12-02-101500-001.log" in texto and texto.endswith("Assinado: (Documentador)\n"), texto))
    codigo, texto = pela_entrada(conferencia, "--rascunho-do-estado", "camada-7")
    resultados.append(("o rascunho de uma camada que não abriu sai como antes, sem \"não consegui abrir\"", codigo == 0 and "ainda sem selo" in texto, texto))
    (raiz / ".delta-11/esteira").rename(raiz / ".delta-11/guardada")
    codigo, texto = pela_entrada(conferencia, "--rascunho-do-estado", "camada-2")
    (raiz / ".delta-11/guardada").rename(raiz / ".delta-11/esteira")
    resultados.append(("o rascunho antes da primeira entrega, sem a pasta da esteira", codigo == 0 and "- SELADO" in texto, texto))
    codigo, texto = pela_entrada(conferencia, "camada-2", "camada-3")
    resultados.append(("dois quadros de uma vez: diz como se usa", codigo == 2 and texto.startswith("uso:"), texto))
    for alvo, dito in ((".delta-11/regras/enderecos.txt",) * 2, (".delta-11/regras", ".delta-11/regras/enderecos.txt"),
                       (".delta-11/esteira/back-2026-12-02-101500-001.log",) * 2, (".delta-11/esteira",) * 2,
                       (".delta-11/quadro/camada-2/linhas/selador-1.md",) * 2, (".delta-11/quadro/camada-2/linhas",) * 2,
                       (".delta-11/quadro/camada-2/abertura.md",) * 2, (".delta-11/quadro/camada-3/abertura.md",) * 2):
        with leitura_negada(raiz / alvo):
            codigo, texto = pela_entrada(conferencia, "--rascunho-do-estado", "camada-2")
        resultados.append((f"o rascunho do estado sem leitura (trocada) de {alvo}: mensagem clara, código 1 e nenhum rascunho pela metade",
                           codigo == 1 and texto.splitlines() == [nao_abriu(dito)], texto))
        if da_permissao:
            with fechado(raiz / alvo):
                codigo, texto = rodar_a_conferencia(raiz, "--rascunho-do-estado", "camada-2")
            resultados.append((f"o rascunho do estado sem leitura (chmod) de {alvo}: mensagem clara, código 1 e nenhum rascunho pela metade",
                               codigo == 1 and texto.splitlines() == [nao_abriu(dito)], texto))

    # ---- a pasta que junta camadas
    raiz = novo("junta", "camada-4-5-r1", "camada-6-7", "camada-6")
    for quadro in ("camada-4-5-r1", "camada-6-7"):
        codigo, texto = rodar_a_conferencia(raiz, quadro)
        resultados.append((f"a pasta {quadro}, que junta camadas, recebe FALTA com o motivo e a saída, e não \"não existe\"",
                           codigo == 1 and texto.splitlines() == [
                               f"FALTA: a pasta {quadro} junta camadas, e cada camada tem a pasta e o selo dela: reabra cada uma pelo nome dela "
                               "(por exemplo `camada-5-r1`)."], texto))
    codigo, texto = rodar_a_conferencia(raiz, "camada-5-6")
    resultados.append(("a pasta que junta camadas e não existe segue como \"não existe\"",
                       codigo == 1 and texto.splitlines() == ["FALTA: o quadro camada-5-6 não existe em .delta-11/quadro/."], texto))

    vazou = [nome for nome, _, saida in resultados if resumo in saida or "lugar-que-nao" in saida]
    resultados.append(("laudo: o resumo e o lugar do achado nunca saem na conferência", not vazou, "; ".join(vazou)))
    return resultados


# ---------------------------------------------------------------- o uso com pessoas próximas e o lançamento (Tarefa 10, F1 a F3)
def casos_do_uso(base: Path) -> list[tuple[str, bool, str]]:
    """F1: o selo da 6 espera o "sim" do dono ao uso com pessoas próximas, depois do laudo. F2: mudança pedida no uso vira pedido próprio, nunca
    brief novo na 5 selada. F3: a 7 só sela com as camadas de 1 a 6 seladas, contadas como o painel conta. As datas vêm do git."""
    resultados: list[tuple[str, bool, str]] = []

    def novo(nome: str, selados: tuple, abertos: tuple, *, com_git: bool = True) -> Path:
        (base / "uso" / nome).mkdir(parents=True)
        raiz = produto_de_mentira(base / "uso" / nome, com_git=com_git)
        for quadro in (*selados, *abertos):
            escrever(raiz, f".delta-11/quadro/{quadro}/abertura.md", "# Abertura\n\nAberta: 2026-12-25 10:00. Tamanho: pequeno.\n")
        for quadro in selados:
            escrever(raiz, f".delta-11/quadro/{quadro}/selo.md", "Decisão: SELADO\n")
        return raiz

    def no_git(raiz: Path, caminho: str, quando: str) -> str:
        escrever(raiz, caminho, "x\n")
        git(raiz, "add", "-f", "--", caminho)
        subprocess.run(["git", "-C", str(raiz), "commit", "-q", "-m", caminho], capture_output=True, check=True,
                       env={**SEM_GIT, "GIT_AUTHOR_DATE": quando, "GIT_COMMITTER_DATE": quando})
        os.utime(raiz / caminho, (time.time(), time.time()))  # a hora de gravação é a de agora, como depois de um clone
        return subprocess.run(["git", "-C", str(raiz), "rev-parse", "HEAD"], capture_output=True, text=True, env=SEM_GIT).stdout.strip()

    def selar_no_git(raiz: Path, quadro: str, quando: str) -> None:
        """O selo SELADO gravado no git antes do brief: só o brief de depois do selo da própria pasta é brief novo."""
        escrever(raiz, f".delta-11/quadro/{quadro}/selo.md", "Decisão: SELADO\n")
        git(raiz, "add", "-f", "--", f".delta-11/quadro/{quadro}/selo.md")
        subprocess.run(["git", "-C", str(raiz), "commit", "-q", "-m", f"selo {quadro}"], capture_output=True, check=True,
                       env={**SEM_GIT, "GIT_AUTHOR_DATE": quando, "GIT_COMMITTER_DATE": quando})

    def laudo(raiz: Path, conteudo: dict) -> None:
        escrever(raiz, ".delta-11/laudo-de-seguranca/laudo.json", json.dumps(conteudo))
        os.utime(raiz / ".delta-11/laudo-de-seguranca/laudo.json", (time.time(), time.time()))  # regravado ou baixado agora

    def caso(nome: str, raiz: Path, quadro: str, certo) -> None:
        linhas = getattr(conferencia, "conferir_o_uso", lambda *_: ["(sem a conferência do uso)"])(raiz, quadro)
        resultados.append((f"uso: {nome}", certo(linhas), "\n".join(linhas)))

    sem_falta = lambda l: bool(l) and not any(x.startswith("FALTA") for x in l)
    sim = "| ATLAS | Uso com pessoas próximas: aprovado pelo dono | {} | feito |\n"
    raiz = novo("sem-o-sim", ("camada-5",), ("camada-6",))
    escrever(raiz, ".delta-11/quadro/camada-6/quadro.md", sim.format("2026-12-25 13:00"))
    caso("sem laudo, o uso não diz OK", raiz, "camada-6", lambda l: not any(x.startswith("OK") for x in l) and any(x.startswith("FALTA") for x in l))
    laudo(raiz, {"versao": "0" * 40, "montado_em": "2026-12-25 12:00:30"})
    escrever(raiz, ".delta-11/quadro/camada-6/quadro.md", "")
    caso("a 6 com laudo e sem o sim do dono: FALTA", raiz, "camada-6",
         lambda l: any(x.startswith("FALTA") and "Uso com pessoas próximas: aprovado pelo dono" in x for x in l))
    escrever(raiz, ".delta-11/quadro/camada-6/quadro.md", sim.format("2026-12-25 11:00"))
    caso("o sim datado antes do laudo: FALTA", raiz, "camada-6", lambda l: any(x.startswith("FALTA: o convite veio antes do laudo") for x in l))
    escrever(raiz, ".delta-11/quadro/camada-6/quadro.md", sim.format("2026-12-25 12:00"))
    caso("o sim no mesmo minuto do laudo (12:00 e 12:00:30): OK", raiz, "camada-6", sem_falta)
    escrever(raiz, ".delta-11/quadro/camada-6/quadro.md", sim.format("2026-12-25 13:00"))
    caso("o sim depois do laudo, com o laudo.json regravado agora (clone): OK", raiz, "camada-6", sem_falta)
    caso("a 5 não fala do uso", raiz, "camada-5", lambda l: l == [])
    versao = no_git(raiz, "logica/entregue.py", "2026-12-25T12:30:00")
    laudo(raiz, {"versao": versao})
    escrever(raiz, ".delta-11/quadro/camada-6/quadro.md", sim.format("2026-12-25 12:10"))
    caso("laudo de antes do campo de data: vale o commit da versão auditada (sim antes dele: FALTA)", raiz, "camada-6",
         lambda l: any(x.startswith("FALTA: o convite veio antes do laudo") for x in l))
    escrever(raiz, ".delta-11/quadro/camada-6/quadro.md", sim.format("2026-12-25 12:30"))
    caso("laudo de antes do campo de data, sim no minuto do commit: OK", raiz, "camada-6", sem_falta)
    escrever(raiz, ".delta-11/quadro/camada-6-r1/abertura.md", "# Abertura\n\nAberta: 2026-12-26 10:00.\n")
    caso("a reaberta da 6 também espera o sim: FALTA", raiz, "camada-6-r1", lambda l: any(SIM_DO_USO_TESTE in x and x.startswith("FALTA") for x in l))

    raiz = novo("brief-na-5", ("camada-5",), ("camada-6",))
    selar_no_git(raiz, "camada-5", "2026-12-25T08:00:00")
    no_git(raiz, ".delta-11/quadro/camada-5/briefs/antigo.md", "2026-12-25T09:00:00")
    caso("brief da 5 de antes da 6 abrir, com hora de gravação de agora (clone): não é falta", raiz, "camada-6",
         lambda l: not any("pedido próprio" in x for x in l))
    no_git(raiz, ".delta-11/quadro/camada-5/briefs/do-uso.md", "2026-12-25T11:00:00")
    esperada = "FALTA: mudança pedida no uso vira pedido próprio (.delta-11/quadro/pedido-<nome>/)"
    caso("brief novo na 5 selada depois de a 6 abrir: FALTA", raiz, "camada-6", lambda l: any(x.startswith(esperada) and "do-uso.md" in x for x in l))
    caso("o mesmo, na conferência da 5", raiz, "camada-5", lambda l: any(x.startswith(esperada) for x in l))

    raiz = novo("brief-na-5-r1", ("camada-5",), ("camada-5-r1", "camada-6-r1"))
    no_git(raiz, ".delta-11/quadro/camada-5-r1/briefs/da-reabertura.md", "2026-12-25T11:00:00")
    caso("brief na 5-r1 aberta, depois de a 6 abrir: a reabertura trabalha, não é falta", raiz, "camada-6-r1",
         lambda l: not any("pedido próprio" in x for x in l))
    selar_no_git(raiz, "camada-5-r1", "2026-12-25T12:00:00")
    caso("o mesmo brief, com a 5-r1 selada depois dele: continua sem falta", raiz, "camada-6-r1",
         lambda l: not any("pedido próprio" in x for x in l))
    no_git(raiz, ".delta-11/quadro/camada-5-r1/briefs/do-uso.md", "2026-12-25T13:00:00")
    caso("brief novo na 5-r1 já selada, com a 6 aberta só como reaberta: FALTA só dele", raiz, "camada-6-r1",
         lambda l: any(x.startswith(esperada) and "do-uso.md" in x and "da-reabertura.md" not in x for x in l))

    raiz = novo("lancamento", ("camada-1", "camada-2", "camada-3", "camada-5", "camada-6"), ("camada-4", "camada-7"))
    caso("a 7 com a 4 sem selo: FALTA que diz qual", raiz, "camada-7",
         lambda l: any(x.startswith("FALTA") and "Camada 4" in x and "Camada 3" not in x for x in l))
    escrever(raiz, ".delta-11/quadro/camada-4-r1/abertura.md", "# Abertura\n")
    escrever(raiz, ".delta-11/quadro/camada-4-r1/selo.md", "Decisão: SELADO\n")
    caso("a 7 com todas de 1 a 6 seladas (a 4 na reaberta): OK", raiz, "camada-7", sem_falta)
    for quadro in ("camada-1", "camada-2", "camada-3", "camada-4-r1", "camada-5", "camada-6"):
        escrever(raiz, f".delta-11/quadro/{quadro}/selo.md", "**Decisão:** selada\n")
    caso("o selo escrito \"Decisão: selada\", como o painel aceita: OK", raiz, "camada-7", sem_falta)
    escrever(raiz, ".delta-11/quadro/camada-3-r1/abertura.md", "# Abertura\n")
    caso("a 3 selada e a 3-r1 aberta: FALTA da 3 e das de cima, como o painel", raiz, "camada-7",
         lambda l: any(x.startswith("FALTA") and all(f"Camada {n}" in x for n in (3, 4, 5, 6)) and "Camada 2" not in x for x in l))

    # o brief fora do git (o motor nunca grava os briefs no git): vale a hora de gravação, com git e sem git
    def gravado_em(raiz: Path, caminho: str, quando: str) -> None:
        escrever(raiz, caminho, "x\n")
        gravado_em_sem_mudar(raiz, caminho, quando)

    def gravado_em_sem_mudar(raiz: Path, caminho: str, quando: str) -> None:
        instante = datetime.strptime(quando, "%Y-%m-%d %H:%M").timestamp()
        os.utime(raiz / caminho, (instante, instante))

    for com_git in (True, False):
        jeito = "com git" if com_git else "sem git"
        raiz = novo(f"brief-fora-do-git-{jeito.replace(' ', '-')}", ("camada-5",), ("camada-6",), com_git=com_git)
        caso_git = (raiz / ".git").exists()
        resultados.append((f"uso: o produto {jeito} foi preparado corretamente", caso_git == com_git, str(raiz)))
        gravado_em(raiz, ".delta-11/quadro/camada-5/selo.md", "2026-12-25 08:00")
        escrever(raiz, ".delta-11/quadro/camada-5/selo.md", "Decisão: SELADO\n")
        gravado_em_sem_mudar(raiz, ".delta-11/quadro/camada-5/selo.md", "2026-12-25 08:00")
        gravado_em(raiz, ".delta-11/quadro/camada-5/briefs/velho.md", "2026-12-25 09:00")
        caso(f"brief da 5 fora do git, gravado antes da 6 abrir ({jeito}): não é falta", raiz, "camada-6",
             lambda l: not any("pedido próprio" in x for x in l))
        gravado_em(raiz, ".delta-11/quadro/camada-5/briefs/do-uso.md", "2026-12-25 11:00")
        caso(f"brief da 5 fora do git, gravado depois de a 6 abrir ({jeito}): FALTA só dele", raiz, "camada-6",
             lambda l: any(x.startswith(esperada) and "do-uso.md" in x and "velho.md" not in x for x in l))

    # o painel.py que erra (ao carregar ou ao contar): FALTA clara, sem derrubar a conferência
    raiz = novo("painel-que-erra", ("camada-5",), ("camada-6", "camada-7"))
    original = getattr(conferencia, "PAINEL", None)
    for onde, codigo in (("ao carregar", "raise ValueError('x')\n"), ("ao contar", "def camadas_seladas(raiz):\n    raise RuntimeError('y')\n")):
        plantado = base / "uso" / f"painel-{onde.replace(' ', '-')}" / "painel.py"
        plantado.parent.mkdir(parents=True)
        plantado.write_text(codigo, encoding="utf-8")
        conferencia.PAINEL = plantado
        for quadro in ("camada-6", "camada-7"):
            try:
                linhas = conferencia.conferir_o_uso(raiz, quadro)
            except Exception as erro:  # o defeito: a conferência inteira cai
                linhas = [f"QUEBROU: {type(erro).__name__} {erro}"]
            resultados.append((f"uso: o painel.py que erra {onde}, na {quadro}: FALTA clara, sem quebrar",
                               any(x.startswith("FALTA: o painel.py errou") for x in linhas), "\n".join(linhas)))
    if original is None:
        del conferencia.PAINEL
    else:
        conferencia.PAINEL = original

    # a abertura sem data escrita: o primeiro commit dela, em hora local (como o brief e o laudo), nunca no fuso de quem fez o commit
    raiz = novo("abertura-sem-data", (), ())
    escrever(raiz, ".delta-11/quadro/camada-6/abertura.md", "# Abertura\n")
    deslocamento = datetime.now().astimezone().utcoffset() + timedelta(hours=3)
    if deslocamento > timedelta(hours=14):
        deslocamento -= timedelta(hours=24)
    fuso = timezone(deslocamento)
    instante = datetime(2026, 12, 25, 10, 0, tzinfo=fuso)
    git(raiz, "add", "-f", "--", ".delta-11/quadro/camada-6/abertura.md")
    subprocess.run(["git", "-C", str(raiz), "commit", "-q", "-m", "abertura"], capture_output=True, check=True,
                   env={**SEM_GIT, "GIT_AUTHOR_DATE": instante.isoformat(), "GIT_COMMITTER_DATE": instante.isoformat()})
    esperado = instante.astimezone().strftime("%Y-%m-%d-%H%M%S")
    achado = conferencia.aberta_em(raiz, "camada-6")
    resultados.append(("uso: a abertura sem data vale pelo commit em hora local", achado == esperado, f"{achado} (esperado {esperado})"))
    resultados += casos_da_linha_do_tempo(base)
    resultados.append(caso_exaustivo_do_brief_novo())
    return resultados


# A linha do tempo da Camada 5 reaberta (revisão 3): todas começam com a 5 aberta. A6 = abre a 6; S5 = sela a 5; R1 = reabre como camada-5-r1;
# Sr1 = sela a r1; B5 = brief na 5 antiga; Br1 = brief na r1. Cada passo é um commit, uma hora depois do anterior.
LINHAS_DO_TEMPO = (
    ("B5 S5 A6", False), ("S5 B5 A6", False), ("S5 A6 B5", True),
    ("S5 A6 R1 Br1", False), ("S5 A6 R1 Br1 Sr1", False), ("S5 A6 R1 Sr1 Br1", True),
    ("S5 A6 R1 B5", True), ("S5 A6 R1 B5 Sr1", True), ("S5 A6 R1 Sr1 B5", True),
    ("S5 R1 Br1 A6 Sr1", False), ("S5 R1 Sr1 A6 Br1", True),
    # relógio torto (revisão 4): "@HH" troca a data do commit; a ordem que vale é a dos commits (ancestralidade), nunca a data
    ("A6 S5@14 B5@12", True), ("A6 B5@14 S5@12", False),
)
PASTA_DO_PASSO = {"S5": "camada-5", "B5": "camada-5", "R1": "camada-5-r1", "Sr1": "camada-5-r1", "Br1": "camada-5-r1", "A6": "camada-6"}


def casos_da_linha_do_tempo(base: Path) -> list[tuple[str, bool, str]]:
    conferencia = carregar_a_conferencia()
    resultados = []
    for numero, (passos, falta) in enumerate((*LINHAS_DO_TEMPO, ("S5 A6 B5", True), ("B5 S5 A6", False))):
        fora_do_git = numero >= len(LINHAS_DO_TEMPO)
        pasta = base / "linha-do-tempo" / f"{numero}"
        pasta.mkdir(parents=True)
        raiz = produto_de_mentira(pasta)
        escrever(raiz, ".delta-11/quadro/camada-5/abertura.md", "# Abertura\n\nAberta: 2026-12-25 09:00. Tamanho: pequeno.\n")
        for hora, passo in enumerate(passos.split(), start=10):
            passo, _, data_torta = passo.partition("@")
            hora = int(data_torta) if data_torta else hora
            quando = f"2026-12-25T{hora:02d}:00:00"
            rel = f".delta-11/quadro/{PASTA_DO_PASSO[passo]}/" + {"S": "selo.md", "B": f"briefs/brief-{hora}.md"}.get(passo[0], "abertura.md")
            escrever(raiz, rel, "Decisão: SELADO\n" if passo[0] == "S" else f"# Abertura\n\nAberta: 2026-12-25 {hora:02d}:00.\n" if passo[0] in "AR" else "x\n")
            if fora_do_git:
                instante = datetime.strptime(quando, "%Y-%m-%dT%H:%M:%S").timestamp()
                os.utime(raiz / rel, (instante, instante))
                continue
            git(raiz, "add", "-f", "--", rel)
            subprocess.run(["git", "-C", str(raiz), "commit", "-q", "-m", passo], capture_output=True, check=True,
                           env={**SEM_GIT, "GIT_AUTHOR_DATE": quando, "GIT_COMMITTER_DATE": quando})
            os.utime(raiz / rel, (time.time(), time.time()))  # a hora de gravação é a de agora, como depois de um clone
        linhas = conferencia.conferir_o_uso(raiz, "camada-6")
        acusou = any("pedido próprio" in x for x in linhas)
        jeito = "fora do git" if fora_do_git else "no git"
        resultados.append((f"uso: linha do tempo \"abre 5, {passos.replace(' ', ', ')}\" ({jeito}): {'FALTA' if falta else 'OK'}",
                           acusou == falta, "\n".join(linhas)))
    return resultados


def caso_exaustivo_do_brief_novo() -> tuple[str, bool, str]:
    """A função pura do brief novo contra um modelo escrito aqui, em todas as sequências de até 6 passos, da menor para a maior, nos quatro
    jeitos de guardar (brief e selo, cada um no git ou fora). Para na primeira que diverge e a mostra."""
    import itertools
    conferencia = carregar_a_conferencia()
    decidir = getattr(conferencia, "brief_novo_no_uso", None)
    if decidir is None:
        return ("uso: a função pura do brief novo bate com o modelo em todas as sequências", False, "falta a função brief_novo_no_uso")
    passos = ("B5", "S5", "A6", "R1", "Br1", "Sr1")

    def valida(seq) -> bool:
        if any(seq.count(p) > 1 for p in ("S5", "A6", "R1", "Sr1")):
            return False
        for i, p in enumerate(seq):
            if p == "R1" and "S5" not in seq[:i]:
                return False
            if p in ("Br1", "Sr1") and "R1" not in seq[:i]:
                return False
        return True

    def modelo(seq, brief_no_git, selo_no_git) -> set[int]:
        """FALTA: o brief veio depois da abertura da 6 e depois do selo da pasta dele. Brief no git com o selo fora: não se sabe, não acusa."""
        faltas = set()
        for i, p in enumerate(seq):
            if p not in ("B5", "Br1"):
                continue
            selo = "S5" if p == "B5" else "Sr1"
            depois_da_6 = "A6" in seq[:i]
            depois_do_selo = selo in seq[:i] and not (brief_no_git and not selo_no_git)
            if depois_da_6 and depois_do_selo:
                faltas.add(i)
        return faltas

    def pela_funcao(seq, brief_no_git, selo_no_git) -> set[int]:
        faltas = set()
        abertura = f"{seq.index('A6'):03d}" if "A6" in seq else ""
        for i, p in enumerate(seq):
            if p not in ("B5", "Br1"):
                continue
            selo = "S5" if p == "B5" else "Sr1"
            s = seq.index(selo) if selo in seq else None
            if decidir(pasta_selada=s is not None, entrou=f"{i:03d}", primeira_abertura_da_6=abertura,
                       commit_do_brief=f"c{i}" if brief_no_git else "",
                       commit_do_selo=f"c{s}" if s is not None and selo_no_git else "",
                       selo_antes_do_brief=s is not None and s < i,
                       gravacao_do_brief=i, gravacao_do_selo=s if s is not None else 0):
                faltas.add(i)
        return faltas

    contadas = 0
    for tamanho in range(0, 7):
        for seq in itertools.product(passos, repeat=tamanho):
            if not valida(seq):
                continue
            for brief_no_git, selo_no_git in itertools.product((True, False), repeat=2):
                contadas += 1
                esperado, achado = modelo(seq, brief_no_git, selo_no_git), pela_funcao(seq, brief_no_git, selo_no_git)
                if esperado != achado:
                    return ("uso: a função pura do brief novo bate com o modelo em todas as sequências", False,
                            f"diverge em \"abre 5, {', '.join(seq)}\" (brief {'no git' if brief_no_git else 'fora'}, selo "
                            f"{'no git' if selo_no_git else 'fora'}): modelo {sorted(esperado)}, função {sorted(achado)}")
    return ("uso: a função pura do brief novo bate com o modelo em todas as sequências", True, f"{contadas} sequências conferidas")


SIM_DO_USO_TESTE = "Uso com pessoas próximas: aprovado pelo dono"


def casos_do_que_falhou_depois_do_commit(base: Path) -> list[tuple[str, bool, str]]:
    """27/12 (e): a entrega que ENTROU e depois falhou numa etapa (ou foi encerrada de fora logo depois) aparece na conferência e no
    rascunho do estado com a etapa e o motivo, e não só no relato: o agente que não escreve `PARA CRONOS:` não a faz sumir."""
    (base / "falhou-depois").mkdir()
    raiz = produto_de_mentira(base / "falhou-depois")
    fim = ("ENTROU: commit abc1234567; depois do commit falhou a etapa `publicar`: defeito na esteira (OSError: sem rede); o que vinha depois "
           "dela não rodou. Não entregue de novo: a mudança já entrou. Escreva esta falha na sua linha `PARA CRONOS:`\n")
    escrever(raiz, ".delta-11/esteira/front-2026-11-27-151600-001.log", "esteira do Delta-11\n" + fim)
    escrever(raiz, ".delta-11/esteira/front-2026-11-27-151700-001.log", "esteira do Delta-11\nENTROU: commit def1234567\n")
    texto = "\n".join(conferencia.conferir(raiz, "camada-2"))
    _, rascunho = rodar_a_conferencia(raiz, "--rascunho-do-estado", "camada-2")
    return [("27/12 (e): a conferência mostra a entrega que entrou e depois falhou, com a etapa e o motivo",
             "front-2026-11-27-151600-001.log" in texto and "`publicar`" in texto and "sem rede" in texto and "def1234567" not in texto, texto),
            ("27/12 (e): o rascunho do estado diz, ao lado do relato, que a entrega falhou depois do commit",
             re.search(r"^- front-2026-11-27-151600-001\.log .*`publicar`", rascunho, re.M) is not None, rascunho)]


# Os avisos automáticos: o relógio avisa o CRONOS (brief incompleto, `PARA CRONOS:` sem destino), a opção
# `--antes-de-distribuir` mostra o que falta antes do primeiro brief, e o fechamento dá FALTA no pedido e na quebra do ataque sem destino.
def titulos_do(modelo: str) -> list[str]:
    return [l[3:].strip() for l in (MOTOR / "modelos" / modelo).read_text(encoding="utf-8").splitlines() if l.startswith("## ")]


def produto_pronto_para_distribuir(quadro: str = "camada-3") -> dict[str, str]:
    """Um produto em que nada falta antes do primeiro brief: o plano com as nove partes, dois briefs completos, o ataque e os estados lidos."""
    partes = {
        "1": "- Vai existir: a lista\n- Como se prova: o teste da lista\n- Fica fora desta camada: o pagamento\n"
             "- **Já existe e será usado, não refeito:** `src/app.js`\n- Não pode mudar: a entrada\n",
        "2": "| Marco | Como se prova | Quem faz | Recebe o quê, de quem | Quem aprova | Até quando | Quem espera | Tipo |\n|---|---|---|---|---|---|---|---|\n"
             "| M1 | o teste | back-1 | nada | Selador | 2026-12-28 | front-1 | fim |\n",
        "3": "| Combinado | Entre quem | O que ficou acertado e onde está escrito | Dono | Como se prova o encaixe |\n|---|---|---|---|---|\n"
             "| a rota dos itens | back-1 e front-1 | a rota em regras.md | back-1 | o teste do encaixe |\n",
        "4": "| Papel | Quantos | Por quê |\n|---|---|---|\n| Construtor | 2 | duas frentes |\n",
        "5": "| Onda | Brief | O que tem de existir | Marco | Arquivos que cria ou altera | Depende de | Até quando | Como se prova |\n|---|---|---|---|---|---|---|---|\n"
             "| 1 | back-1 | a rota | M1 | `src/api.js` | — | 2026-12-28 | o teste da rota |\n"
             "| 2 | front-1 | a lista | M1 | `src/lista.js` | back-1 | 2026-12-28 | o teste da lista |\n",
        "6": "| Decisão | De quem é | O que ficou decidido | Por quê, ou onde está escrito | Briefs que dependem |\n|---|---|---|---|---|\n"
             "| o formato | CRONOS | JSON | regras.md | back-1 |\n",
        "7": "| O que é | Briefs que usam | Onde está | Quem testou, quando e o que respondeu |\n|---|---|---|---|\n"
             "| a base | back-1 | `src/app.js` | back-1, 27/12, respondeu certo |\n",
        "8": "- [x] conferido\n\n**O que esta camada herda:** nada a herdar\n\nEstados lidos: camada-1.md e camada-2.md.\n\n**O ataque:**\n\n"
             "Itens percorridos: nas regras do produto, não se aplica (Camada 3); no plano de tarefas, 10 de 10.\n\n"
             "| Quem atacou | O quê (regras ou plano) e a linha atingida | Caso (1 a 6, `achado` ou `fora dos seis`) | Como dá errado | Destino | Reconferido |\n"
             "|---|---|---|---|---|---|\n| destruidor-1 | plano, parte 5, front-1 | 2 | sem a prova | consertado | sim |\n",
        "9": "Nada mudou.\n",
    }
    plano = "# Plano de tarefas\n\n" + "".join(f"## {t}\n\n{partes[t[0]]}\n" for t in titulos_do("plano-de-tarefas.md") if t[0].isdigit())
    def brief(arquivo: str, anexo: str = "`src/app.js`") -> str:
        corpo = {"Peças prontas": "não se aplica: nada pronto serve aqui", "Limites": f"Arquivos: `{arquivo}`", "Anexos": anexo}
        return "# Brief\n\n" + "".join(f"## {t}\n\n{corpo.get(t, 'o conteúdo de ' + t.lower())}\n\n" for t in titulos_do("brief.md"))
    relato = "# Linha de destruidor-1\n\n" + "".join(f"Percorri: plano-de-tarefas.md parte {n} — nada\n" for n in range(10)) + "Percorridos: 10 de 10\n"
    arquivos = {f".delta-11/motor/modelos/{m.name}": m.read_text(encoding="utf-8") for m in (MOTOR / "modelos").glob("*.md")}
    arquivos.update({
        ".delta-11/motor/valores.json": json.dumps({"valores": {"brief_max": [300, "palavras"], "palavras_por_pagina": [500, "palavras"],
                                                                 "pedido_parado_minutos": [10, "minutos"]}, "palavras_proibidas": []}),
        f".delta-11/quadro/{quadro}/plano-de-tarefas.md": plano,
        f".delta-11/quadro/{quadro}/quadro.md": "# Quadro\n\nSituação: aberto\n\n## Briefs\n\n"
            "| Brief | Território | Quem faz (linha) | Depende de | Começou | Acabou | Situação |\n|---|---|---|---|---|---|---|\n"
            "| back-1 | src/ | back-1 | — | | | a fazer |\n| front-1 | src/ | front-1 | back-1 | | | a fazer |\n\n"
            "## Pedidos dos agentes\n\n| Linha de quem pediu | O que pediu | Arquivo comum, se for | Destino |\n|---|---|---|---|\n",
        f".delta-11/quadro/{quadro}/briefs/back-1.md": brief("src/api.js"),
        f".delta-11/quadro/{quadro}/briefs/front-1.md": brief("src/lista.js"),
        f".delta-11/quadro/{quadro}/linhas/destruidor-1.md": relato,
        ".delta-11/estado/camada-1.md": "# Estado\n\n## Decidido não fazer\n\n- nunca o pagamento\n",
        ".delta-11/estado/camada-2.md": "# Estado\n\n## Decidido não fazer\n\n- é da Camada 5 o cadastro\n",
        "src/app.js": "a\n", "src/api.js": "b\n", "src/lista.js": "c\n",
    })
    return arquivos


def montar_o_produto(base: Path, nome: str, arquivos: dict[str, str]) -> Path:
    raiz = base / nome
    for rel, texto in arquivos.items():
        if texto is not None:
            escrever(raiz, rel, texto)
    git(raiz, "init", "-q")
    git(raiz, "add", "-A")
    git(raiz, "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "o produto")
    return raiz


def casos_dos_sinais_no_pedido(base: Path) -> list[tuple[str, bool, str]]:
    """O aviso e o fechamento têm de reconhecer o mesmo pedido inteiro na tabela de quatro colunas."""
    pronto = produto_pronto_para_distribuir()
    quadro = ".delta-11/quadro/camada-3/"
    resultados = []
    for numero, (pedido, linha, atendido) in enumerate([
        ("???", "| front-1 | - | | back-1 faz |", False),
        ("???", "", False),
        ("ler | gravar", r"| front-1 | ler \| gravar | | back-1 faz |", True),
        ("ler | gravar", "| front-1 | ler gravar | | back-1 faz |", True),
        ("ler | gravar", "| front-1 | ler | | back-1 faz |", False),
        ("ler | gravar", "| front-1 | ler | gravar | | back-1 faz |", False),
        ("ler | gravar", "| front-1 | ler gravar | | back-1 faz | extra |", False),
    ]):
        raiz = base / f"sinais-no-pedido-{numero}"
        escrever(raiz, quadro + "linhas/front-1.md", f"PARA CRONOS: {pedido}\n")
        escrever(raiz, quadro + "quadro.md", pronto[quadro + "quadro.md"] + linha + "\n")
        escrever(raiz, ".delta-11/motor/valores.json", pronto[".delta-11/motor/valores.json"])
        avisos = conferencia.avisos_ao_cronos(raiz, ["camada-3"], {}, raiz / "avisados.json", 1_000_000.0)
        fechamento = conferencia.ao_fechar(raiz, "camada-3")
        for etapa, saida, inicio in [("aviso", avisos, "PARA CRONOS"), ("fechamento", fechamento, "FALTA:")]:
            nome = f'{etapa} — "{pedido}" com {linha or "a tabela vazia"}: {"atendido" if atendido else "sem destino"}'
            certo = not saida if atendido else (len(saida) == 1 and saida[0].startswith(inicio)
                                                and "sem destino" in saida[0] and f'front-1.md pediu "{pedido}"' in saida[0])
            resultados.append((nome, certo, "\n".join(saida) or "nenhuma mensagem"))
    return resultados


def casos_dos_avisos_automaticos(base: Path) -> list[tuple[str, bool, str]]:
    resultados: list[tuple[str, bool, str]] = []
    pronto = produto_pronto_para_distribuir()
    q = ".delta-11/quadro/camada-3/"
    plano, quadro_md = pronto[q + "plano-de-tarefas.md"], pronto[q + "quadro.md"]
    contador = iter(range(1000))

    def antes(mudancas: dict[str, str | None], quadro: str = "camada-3", de: dict[str, str] | None = None) -> str:
        arquivos = {**(de or pronto), **mudancas}
        raiz = montar_o_produto(base, f"distribuir-{next(contador)}", arquivos)
        try:
            return "\n".join(conferencia.antes_de_distribuir(raiz, quadro))
        except AttributeError as erro:  # o motor sem a conferência
            return f"sem a opção: {erro}"

    def caso(nome: str, saida: str, *esperados: str, sem: tuple[str, ...] = ()) -> None:
        resultados.append((nome, all(e in saida for e in esperados) and not any(s in saida for s in sem), saida))

    saida = antes({})
    caso("antes de distribuir: o plano de tarefas completo, os briefs completos e o ataque feito não têm FALTA", saida,
         "OK: o plano de tarefas com as nove partes.", "INFORMA: em fila: front-1 (espera back-1); independentes: back-1.", sem=("FALTA",))
    raiz = montar_o_produto(base, "distribuir-pela-caixa", pronto)
    feito = subprocess.run([sys.executable, "-I", "-B", str(CONFERENCIA), "--antes-de-distribuir", "camada-3"], cwd=raiz, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
    caso("antes de distribuir: a opção `--antes-de-distribuir <X>` roda pelo programa e sai 0 sem FALTA", feito.stdout + feito.stderr + str(feito.returncode),
         "OK: o plano de tarefas com as nove partes.", "0", sem=("FALTA", "uso:"))
    caso("antes de distribuir: o plano de tarefas ausente é FALTA", antes({q + "plano-de-tarefas.md": None}), "FALTA: camada-3 sem o plano de tarefas")
    caso("antes de distribuir: o plano com parte faltando diz qual", antes({q + "plano-de-tarefas.md": plano.replace("## 4. Time", "## Time")}),
         "FALTA: no plano de tarefas, a(s) parte(s) ausente(s): 4. Time.")
    brief_back = pronto[q + "briefs/back-1.md"]
    criterio = brief_back.split("## Critério\n\n")[1].split("\n\n")[0]
    molde = next(l for l in (MOTOR / "modelos" / "brief.md").read_text(encoding="utf-8").split("## Critério\n")[1].splitlines() if l.strip())
    for como, texto, esperado in (("ausente", brief_back.replace("## Critério\n\n" + criterio + "\n\n", ""), "\"Critério\" ausente"),
                                  ("vazio", brief_back.replace(criterio, ""), "\"Critério\" em branco"),
                                  ("com o molde", brief_back.replace(criterio, molde), "\"Critério\" em branco"),
                                  ("com `não se aplica` sem o motivo", brief_back.replace(criterio, "não se aplica."), "\"Critério\" com `não se aplica` sem o motivo")):
        caso(f"antes de distribuir: o brief com campo {como} é FALTA e diz qual", antes({q + "briefs/back-1.md": texto}), f"FALTA: o brief camada-3/briefs/back-1.md tem seção {esperado}")
    caso("antes de distribuir: `não se aplica` com motivo conta como preenchido", saida, "OK: o plano de tarefas com as nove partes.", sem=("Peças prontas",))
    caso("antes de distribuir: o combinado sem dono é FALTA", antes({q + "plano-de-tarefas.md": plano.replace("| a rota em regras.md | back-1 |", "| a rota em regras.md | |")}),
         "FALTA: combinado sem \"Dono\": a rota dos itens.")
    caso("antes de distribuir: a tarefa sem prova é FALTA", antes({q + "plano-de-tarefas.md": plano.replace("| o teste da lista |", "| — |")}),
         "FALTA: tarefa sem \"Como se prova\": 2.")
    caso("antes de distribuir: a tarefa sem brief e o brief sem tarefa são FALTA", antes({q + "briefs/front-1.md": None, q + "briefs/extra-1.md": brief_back}),
         "FALTA: tarefa sem brief: front-1.", "FALTA: brief sem tarefa no plano: extra-1.")
    caso("antes de distribuir: \"Depende de\" diferente no plano e no quadro é FALTA",
         antes({q + "quadro.md": quadro_md.replace("| front-1 | back-1 |", "| front-1 | — |")}), "FALTA: \"Depende de\" de front-1 diferente no plano (back-1) e no quadro (nada).")
    caso("antes de distribuir: a decisão à espera do dono e a peça sem teste são FALTA",
         antes({q + "plano-de-tarefas.md": plano.replace("| JSON |", "| à espera do dono |").replace("| back-1, 27/12, respondeu certo |", "| |")}),
         "FALTA: decisão em aberto: o formato.", "FALTA: peça ou acesso sem \"Quem testou\": a base.")
    caso("antes de distribuir: o material citado que não existe é FALTA, e a palavra de decisão sai INFORMA",
         antes({q + "briefs/back-1.md": brief_back.replace("## Anexos\n\n`src/app.js`", "## Anexos\n\n`src/falta.js`").replace("o conteúdo de o que produzir", "definir a rota")}),
         "FALTA: o brief camada-3/briefs/back-1.md cita material que não existe: src/falta.js.", "INFORMA: palavra de decisão", "back-1.md (\"definir\")")
    caso("antes de distribuir: o brief acima de `brief_max` é FALTA", antes({q + "briefs/back-1.md": brief_back + "palavra " * 300}),
         "FALTA: o brief camada-3/briefs/back-1.md com", "acima de `brief_max` (300)")
    caso("antes de distribuir: o mesmo arquivo em dois briefs do mesmo quadro é FALTA", antes({q + "briefs/front-1.md": brief_back}),
         "FALTA: o arquivo src/api.js em dois briefs ainda presos")
    equipes = {k.replace("camada-3", "camada-5"): v for k, v in pronto.items()}
    equipes[".delta-11/estado/camada-3.md"] = equipes[".delta-11/estado/camada-4.md"] = "# Estado\n\n## Decidido não fazer\n\n- nunca o pagamento\n"
    def brief_da_equipe(arquivo: str) -> str:
        return pronto[q + "briefs/back-1.md"].replace("src/api.js", arquivo)
    equipes.update({".delta-11/quadro/funcionalidade-loja/briefs/loja-1.md": brief_da_equipe("src/comum.js"),
                    ".delta-11/quadro/funcionalidade-conta/briefs/conta-1.md": brief_da_equipe("src/comum.js"),
                    ".delta-11/quadro/funcionalidade-conta/quadro.md": "# Quadro\n\nSituação: aberto\n\n## Briefs\n\n"
                    "| Brief | Território | Quem faz (linha) | Depende de | Começou | Acabou | Situação |\n|---|---|---|---|---|---|---|\n| conta-1 | src/ | conta-1 | — | | | a fazer |\n"})
    dois = antes({}, "funcionalidade-loja", equipes)
    solto = antes({".delta-11/quadro/funcionalidade-conta/quadro.md": equipes[".delta-11/quadro/funcionalidade-conta/quadro.md"].replace("| a fazer |", "| entrou |")},
                  "funcionalidade-loja", equipes)
    caso("antes de distribuir: o mesmo arquivo em dois briefs de equipes diferentes é FALTA; o brief que já entrou solta o arquivo", dois + "\n---\n" + solto,
         "FALTA: o arquivo src/comum.js em dois briefs ainda presos (a fazer, trabalhando ou bloqueado): funcionalidade-conta/conta-1, funcionalidade-loja/loja-1.")
    resultados[-1] = (resultados[-1][0], resultados[-1][1] and "src/comum.js em dois" not in solto, resultados[-1][2])
    quadro_da_conta = equipes[".delta-11/quadro/funcionalidade-conta/quadro.md"]
    preso = "FALTA: o arquivo src/comum.js em dois briefs ainda presos"
    for situacao, prende in (("trabalhando", True), ("bloqueado: espera a chave", True), ("substituído", False), ("entrou", False), ("**trabalhando**", True),
                             ("`bloqueado`", True), ("em andamento", True), ("devolvido", True)):  # só "entrou" e "substituído" soltam; o resto prende
        saida_ = antes({".delta-11/quadro/funcionalidade-conta/quadro.md": quadro_da_conta.replace("| a fazer |", f"| {situacao} |")}, "funcionalidade-loja", equipes)
        caso(f"antes de distribuir: o brief \"{situacao}\" {'prende' if prende else 'solta'} o arquivo", saida_, *((preso,) if prende else ()), sem=(() if prende else (preso,)))
    devolvido = quadro_da_conta.replace("| a fazer |", "| trabalhando |") + ("\n## Briefs devolvidos e agentes substituídos (a conta do peso)\n\n"
                "| Brief | O que aconteceu | Quando |\n|---|---|---|\n| conta-1 | devolvido pelo Inspetor | 2026-12-27 10:00 |\n")
    caso("antes de distribuir: o brief devolvido pelo Inspetor continua \"trabalhando\" e prende o arquivo",
         antes({".delta-11/quadro/funcionalidade-conta/quadro.md": devolvido}, "funcionalidade-loja", equipes), preso)
    do_modelo = next(l for l in (MOTOR / "modelos" / "quadro.md").read_text(encoding="utf-8").splitlines() if l.startswith("A Situação de cada brief"))
    caso("antes de distribuir: as cinco palavras da Situação no modelo do quadro são as que este teste confere",
         str([p.split(":")[0] for p in do_modelo.split("): ")[1].split(". ")[0].rstrip(".").split(" | ")]), str(["a fazer", "trabalhando", "bloqueado", "entrou", "substituído"]))
    sem_ataque = plano.split("**O ataque:**")[0] + "\n## 9. O que mudou depois do começo\n\nNada mudou.\n"
    caso("antes de distribuir: o plano sem ataque é FALTA", antes({q + "plano-de-tarefas.md": sem_ataque, q + "linhas/destruidor-1.md": None}),
         "FALTA: o plano de tarefas sem o relato do ataque", "FALTA: a parte 8 do plano sem as quebras do ataque")
    caso("antes de distribuir: a quebra sem destino é FALTA, e com destino não", antes({q + "plano-de-tarefas.md": plano.replace("| consertado |", "| |")}),
         "FALTA: quebra ou achado do ataque sem destino")
    caso("antes de distribuir: a quebra com destino não é FALTA", saida, "OK: o plano de tarefas com as nove partes.", sem=("quebra ou achado do ataque sem destino",))
    nada = plano.split("| Quem atacou")[0] + "Ataque: não consegui quebrar.\n\n## 9. O que mudou depois do começo\n\nNada mudou.\n"
    caso("antes de distribuir: o ataque que não achou nada (\"não consegui quebrar\") não é FALTA",
         antes({q + "plano-de-tarefas.md": nada, q + "linhas/destruidor-1.md": pronto[q + "linhas/destruidor-1.md"] + "não consegui quebrar\n"}), "OK: o plano de tarefas com as nove partes.", sem=("FALTA",))
    caso("antes de distribuir: o \"não consegui quebrar\" sem os itens percorridos é FALTA",
         antes({q + "plano-de-tarefas.md": nada, q + "linhas/destruidor-1.md": "# Linha de destruidor-1\n\nnão consegui quebrar\n"}),
         "FALTA: no relato do ataque (destruidor-1.md), \"não consegui quebrar\" sem os itens percorridos")
    # Defeito B1: os itens percorridos só são do ataque da preparação (regras e plano), nunca do Destruidor do passo 5.
    sem_itens = "# Linha de destruidor\n\nnão consegui quebrar\n"
    do_plano = pronto[q + "linhas/destruidor-1.md"] + "não consegui quebrar\n"
    caso("antes de distribuir: rodar de novo depois do Destruidor do passo 5 (sem itens, pela regra) não é FALTA",
         antes({q + "plano-de-tarefas.md": nada, q + "linhas/destruidor-1.md": do_plano, q + "linhas/destruidor-2.md": sem_itens}),
         "OK: o plano de tarefas com as nove partes.", sem=("FALTA",))
    q2 = ".delta-11/quadro/camada-2/"
    da_dois = {**produto_pronto_para_distribuir("camada-2"), ".delta-11/regras/regras.md": "# Regras\n\n- R1\n- R2\n"}
    da_dois[q2 + "plano-de-tarefas.md"] = nada.replace("não se aplica (Camada 3)", "2 de 2")
    das_regras = "# Linha de destruidor-1\n\nPercorri: regras/regras.md R1 — nada\nPercorri: regras/regras.md R2 — nada\nPercorridos: 2 de 2\n\nnão consegui quebrar\n"
    caso("antes de distribuir: na Camada 2, o ataque às regras com itens não cobre o ataque ao plano sem itens",
         antes({q2 + "linhas/destruidor-1.md": das_regras, q2 + "linhas/destruidor-2.md": sem_itens}, "camada-2", da_dois),
         "FALTA: no relato do ataque (destruidor-2.md), \"não consegui quebrar\" sem os itens percorridos")
    caso("antes de distribuir: na Camada 2, com os dois ataques com itens, o Destruidor do passo 5 não é FALTA",
         antes({q2 + "linhas/destruidor-1.md": das_regras, q2 + "linhas/destruidor-2.md": do_plano, q2 + "linhas/destruidor-3.md": sem_itens},
               "camada-2", da_dois), "OK: o plano de tarefas com as nove partes.", sem=("FALTA",))
    # Cada revisão tem o seu relato completo. O total das regras não substitui o do plano.
    ataque2 = q2 + "linhas/destruidor-1.md"
    ataque3 = q + "linhas/destruidor-1.md"
    caso("na Camada 2 só rever as regras deixa o plano sem revisão",
         antes({ataque2: das_regras}, "camada-2", da_dois), "FALTA:", "plano")
    curto = ("Percorri: plano-de-tarefas.md parte 5, back-1 — nada\n"
             "Percorri: plano-de-tarefas.md parte 8, cruzamento com as regras — nada\nPercorridos: 2 de 2\n")
    caso("um plano com mais de duas linhas não admite a contagem das duas regras",
         antes({ataque2: das_regras, q2 + "linhas/destruidor-2.md": curto}, "camada-2", da_dois), "FALTA:")
    enderecos = ("5, back-1", "5, front-1", "1, Vai existir", "1, Como se prova", "1, Fica fora desta camada",
                 "1, Já existe", "1, Não pode mudar", "3, a rota dos itens", "6, o formato", "7, a base", "8, cruzamento com as regras do produto")
    relato_completo = "# Linha de destruidor-1\n\n## Relato\n" + "".join(
        f"Percorri: plano-de-tarefas.md parte {item} — conferido\n" for item in enderecos) + "Percorridos: 11 de 11\n"
    sem_quebra = relato_completo + "não consegui quebrar\nFora dos seis casos: nada\n"
    plano11 = {q + "plano-de-tarefas.md": nada.replace("10 de 10", "11 de 11")}
    caso("todas as tarefas no relato, uma vez cada", antes({**plano11, ataque3: sem_quebra}), "OK:", sem=("FALTA:",))
    caso("repetir uma tarefa não cobre a outra", antes({**plano11, ataque3: sem_quebra.replace("5, front-1", "5, back-1")}), "FALTA:", "front-1")
    caso("também é preciso contar no relato", antes({**plano11, ataque3: sem_quebra.replace("Percorridos: 11 de 11\n", "")}), "FALTA:")
    quebras = relato_completo + "".join(
        f"Linha atingida: plano-de-tarefas.md parte 5, {brief}\nCaso: {numero}\nComo dá errado: {problema}\nComo conferir: {prova}\n"
        for brief, numero, problema, prova in (("front-1", 2, "sem a prova", "abrir a lista vazia"),
                                               ("back-1", 3, "a rota devolve XML", "ler a resposta da rota")))
    parcial = montar_o_produto(base, "quebra-parcial", {**pronto, ataque3: quebras, q + "plano-de-tarefas.md": plano.replace("10 de 10", "11 de 11")})
    for nome, etapa in (("distribuir", conferencia.antes_de_distribuir), ("fechar", conferencia.ao_fechar)):
        caso(f"antes de {nome}, aponta a quebra que não chegou à tabela", "\n".join(etapa(parcial, "camada-3")), "FALTA:", "back-1")
    modelo = conferencia.secoes(pronto[".delta-11/motor/modelos/brief.md"])
    intacto = brief_back
    for titulo in ("Limites", "Ficha de segurança"):
        intacto = intacto.replace("## " + titulo + "\n" + conferencia.secoes(brief_back)[titulo], "## " + titulo + "\n" + modelo[titulo])
    caso("rótulos do molde ainda não são respostas", antes({q + "briefs/back-1.md": intacto}), '"Limites" em branco', '"Ficha de segurança" em branco')
    contrato = brief_back.replace("## Dependências\n", "## Dependências\nContrato recebido do FRONT em `docs/contrato-ausente.md`.\n")
    caso("o contrato recebido de outra equipe deve existir", antes({q + "briefs/back-1.md": contrato}), "FALTA:", "docs/contrato-ausente.md")
    linha = "linhas/front-1.md"
    pedido = "Incluir a tela no menu."
    solicitacao = f"PARA CRONOS: {pedido}\n"
    pendente = montar_o_produto(base, "aguarda-destino", {**pronto, q + linha: solicitacao,
                                 q + "quadro.md": quadro_md + f"| front-1 | {pedido} | menu.js | pendente |\n"})
    caso("o destino pendente continua sem resposta", "\n".join(conferencia.ao_fechar(pendente, "camada-3")), "FALTA:", pedido)
    for camada in ("camada-5", "camada-4-5-r1"):
        pasta = f".delta-11/quadro/{camada}/"
        duplo = {pasta + "quadro.md": quadro_md + f"| funcionalidade-loja/{linha} | {pedido} | menu.js | back-3 |\n"}
        for equipe in ("loja", "agenda"):
            prefixo = f".delta-11/quadro/funcionalidade-{equipe}/"
            duplo[prefixo + "quadro.md"] = quadro_md
            duplo[prefixo + linha] = solicitacao
        duas = montar_o_produto(base, "pedidos-em-" + camada, duplo)
        caso("um destino atende só à equipe certa em " + camada,
             str(conferencia.pedidos_sem_destino(duas, "funcionalidade-agenda")), pedido)
        caso("a equipe atendida fica sem aviso em " + camada,
             str(conferencia.pedidos_sem_destino(duas, "funcionalidade-loja")), "[]")
        conjunto = {k.replace("camada-3", camada): v for k, v in pronto.items()}
        conjunto[".delta-11/quadro/funcionalidade-loja/briefs/front-1.md"] = conjunto.pop(pasta + "briefs/front-1.md")
        conjunto[".delta-11/quadro/funcionalidade-loja/quadro.md"] = quadro_md
        caso("a camada encontra o brief da equipe em " + camada, antes({}, camada, conjunto),
             "OK:", sem=("tarefa sem brief: front-1",))
    caso("uma rota de serviço em Dependências não é um arquivo local",
         antes({q + "briefs/back-1.md": brief_back.replace("## Dependências\n", "## Dependências\nRota do BACK `/api/itens`, testada em 26/12.\n")}),
         "OK:", sem=("FALTA:",))
    sem_plano = montar_o_produto(base, "relato-sem-plano", {**pronto, ataque3: quebras, q + "plano-de-tarefas.md": None})
    caso("a perda do plano não resolve a quebra", "\n".join(conferencia.ao_fechar(sem_plano, "camada-3")), "FALTA:", "back-1")
    quinta = ".delta-11/quadro/camada-5/"
    duplas = {k.replace("camada-3", "camada-5"): v for k, v in pronto.items()}
    duplas[".delta-11/regras/enderecos.txt"] = "funcionalidades modulos/\n"
    for i in (3, 4):
        duplas[f".delta-11/estado/camada-{i}.md"] = "# Estado\n\n## Decidido não fazer\n\n- nunca o pagamento\n"
    local = duplas.pop(quinta + "briefs/front-1.md")
    tarefa = next(l for l in plano.splitlines() if l.startswith("| 2 | front-1 |"))
    destinos = ("agenda", "loja")
    novos = "\n".join(tarefa.replace("src/lista.js", f"modulos/{nome}/lista.js") for nome in destinos)
    duplas[quinta + "plano-de-tarefas.md"] = plano.replace(tarefa, novos).replace("10 de 10", "11 de 11").replace("e camada-2.md", "e camada-2.md, camada-3.md e camada-4.md")
    duplas[quinta + "linhas/destruidor-1.md"] = do_plano.replace("Percorridos: 10 de 10", "Percorri: plano-de-tarefas.md parte 5, front-1 — nada\nPercorridos: 11 de 11")
    duplas[quinta + "quadro.md"] = "\n".join(l for l in quadro_md.splitlines() if not l.startswith("| front-1 |"))
    locais = []
    for nome in destinos:
        equipe = ".delta-11/quadro/funcionalidade-" + nome + "/"
        duplas[equipe + "quadro.md"] = "\n".join(l for l in quadro_md.splitlines() if not l.startswith("| back-1 |"))
        locais.append(equipe + "briefs/front-1.md")
        duplas[locais[-1]] = local.replace("src/lista.js", f"modulos/{nome}/lista.js")
    caso("dois front-1 em pastas próprias são distintos", antes({}, "camada-5", duplas), "OK:", sem=("FALTA:",))
    caso("o front-1 da loja não cobre a ausência do brief da agenda", antes({locais[0]: None}, "camada-5", duplas),
         "FALTA: tarefa sem brief: funcionalidade-agenda/front-1")
    caso("a agenda precisa preencher o próprio brief", antes({locais[0]: ""}, "camada-5", duplas),
         "FALTA: o brief funcionalidade-agenda/briefs/front-1.md")
    comum = local.replace("src/lista.js", "src/menu.js")
    caso("o mesmo arquivo nos dois front-1 é apontado", antes(dict.fromkeys(locais, comum), "camada-5", duplas),
         "FALTA: o arquivo src/menu.js em dois briefs", "funcionalidade-agenda", "funcionalidade-loja")
    # Avisos indevidos: a conta do plano, a reconferência, o endereço pelo nome do arquivo, a conta das regras, a linha do "não consegui quebrar".
    relato_ok = pronto[q + "linhas/destruidor-1.md"] + "não consegui quebrar\n"
    com_cruzamento = relato_ok.replace("Percorridos: 10 de 10", "Percorri: parte 8, o cruzamento com as regras do produto — nada\nPercorridos: 11 de 11")
    caso("antes de distribuir: o item do cruzamento da parte 8 entra na conta do plano (o roteiro manda percorrê-lo)",
         antes({q + "plano-de-tarefas.md": nada.replace("no plano de tarefas, 10 de 10", "no plano de tarefas, 11 de 11"), q + "linhas/destruidor-1.md": com_cruzamento}),
         "OK: o plano de tarefas com as nove partes.", sem=("a contagem não fecha",))
    reconferido = relato_ok + "\n## Relato da reconferência (Parada)\n\nPercorri: plano-de-tarefas.md parte 5 — nada\nPercorri: plano-de-tarefas.md parte 3 — nada\nPercorridos: 2 de 2\n"
    caso("antes de distribuir: a reconferência conta só as linhas ligadas ao conserto, não o plano inteiro",
         antes({q + "plano-de-tarefas.md": nada, q + "linhas/destruidor-1.md": reconferido}), "OK: o plano de tarefas com as nove partes.", sem=("a contagem não fecha",))
    caso("antes de distribuir: o endereço pelo nome do arquivo que existe nas pastas do produto não é FALTA",
         antes({q2 + "linhas/destruidor-1.md": das_regras.replace("regras/regras.md", "regras.md,"), q2 + "linhas/destruidor-2.md": do_plano}, "camada-2", da_dois),
         "OK: o plano de tarefas com as nove partes.", sem=("endereço que não existe",))
    regras_em_secoes = {**da_dois, ".delta-11/regras/regras.md": "# Regras\n\n- R1\n- R2\n\n## R3. O dado guardado\nOs itens, gravados pela rota.\n\n"
                        "## R4. Permissão, segredo, gasto e ameaças\nNenhum.\n", q2 + "plano-de-tarefas.md": da_dois[q2 + "plano-de-tarefas.md"].replace("2 de 2", "4 de 4")}
    quatro = das_regras.replace("Percorridos: 2 de 2", "Percorri: regras/regras.md R3, \"O dado guardado\" — nada\n"
                                "Percorri: regras/regras.md R4, \"Permissão, segredo, gasto e ameaças\" — nada\nPercorridos: 4 de 4")
    caso("antes de distribuir: o dado guardado e a permissão, que o roteiro manda percorrer, entram na conta das regras",
         antes({q2 + "linhas/destruidor-1.md": quatro, q2 + "linhas/destruidor-2.md": do_plano}, "camada-2", regras_em_secoes),
         "OK: o plano de tarefas com as nove partes.", sem=("FALTA",))
    linha_nada = plano.replace("| destruidor-1 | plano, parte 5, front-1 | 2 | sem a prova | consertado | sim |",
                               "| destruidor-1 | plano | não se aplica | não consegui quebrar | não se aplica | não se aplica |")
    caso("antes de distribuir: a linha da tabela com \"não consegui quebrar\" não é quebra sem destino",
         antes({q + "plano-de-tarefas.md": linha_nada, q + "linhas/destruidor-1.md": relato_ok}), "OK: o plano de tarefas com as nove partes.", sem=("sem destino",))
    # o que o conserto das FALTAs falsas NÃO pode deixar passar
    uma_pulada = relato_ok.replace("Percorri: plano-de-tarefas.md parte 3 — nada\n", "Percorri: parte 8, o cruzamento com as regras do produto — nada\n")
    caso("antes de distribuir: o cruzamento percorrido não esconde uma linha do plano pulada",
         antes({q + "plano-de-tarefas.md": nada, q + "linhas/destruidor-1.md": uma_pulada}), "a contagem não fecha: plano de tarefas, 10 itens, e o programa conta 11")
    caso("antes de distribuir: reconferência incompleta continua FALTA",
         antes({q + "plano-de-tarefas.md": nada, q + "linhas/destruidor-1.md": reconferido.replace("Percorridos: 2 de 2", "Percorridos: 2 de 3")}), "item ausente: 2 de 3")
    caso("antes de distribuir: só o nome de um arquivo que não existe continua FALTA",
         antes({q2 + "linhas/destruidor-1.md": das_regras.replace("regras/regras.md", "nao-existe.md"), q2 + "linhas/destruidor-2.md": do_plano}, "camada-2", da_dois),
         "endereço que não existe")
    repetida = quatro.replace("Percorri: regras/regras.md R2 — nada", "Percorri: regras/regras.md R1 — nada")
    caso("antes de distribuir: regra em lista pulada, com outra repetida no lugar, continua FALTA",
         antes({q2 + "linhas/destruidor-1.md": repetida, q2 + "linhas/destruidor-2.md": do_plano}, "camada-2", regras_em_secoes),
         "regra sem linha: R2 ")
    caso("antes de distribuir: regras percorridas só na lista, sem o texto corrido, continuam FALTA",
         antes({q2 + "linhas/destruidor-1.md": das_regras, q2 + "linhas/destruidor-2.md": do_plano}, "camada-2",
               {**regras_em_secoes, q2 + "plano-de-tarefas.md": da_dois[q2 + "plano-de-tarefas.md"]}),
         "a contagem não fecha: regras do produto, 2 itens, e o programa conta pelo menos 4")
    for nome, linha in (("com o caso preenchido", "| destruidor-1 | regras | 2 | não consegui quebrar | | |"),
                        ("seguida de uma quebra", "| destruidor-1 | regras | não se aplica | não consegui quebrar a trava, mas o dado vaza | | |")):
        caso(f"antes de distribuir: a linha \"não consegui quebrar\" {nome} continua sem destino",
             antes({q + "plano-de-tarefas.md": linha_nada.replace("| destruidor-1 | plano | não se aplica | não consegui quebrar | não se aplica | não se aplica |", linha),
                    q + "linhas/destruidor-1.md": relato_ok}), "sem destino")
    # "Depende de": o código com o nome entre parênteses é o mesmo código (produto-02, vermelho-plantado).
    def depende(no_plano: str, no_quadro: str):
        return antes({q + "plano-de-tarefas.md": plano.replace("| back-1 | 2026-12-28 | o teste da lista |", f"| {no_plano} | 2026-12-28 | o teste da lista |"),
                      q + "quadro.md": quadro_md.replace("| front-1 | back-1 |", f"| front-1 | {no_quadro} |")})
    diferente = "\"Depende de\" de front-1 diferente"
    for como, no_plano, no_quadro in (("o marco com o nome entre parênteses é o mesmo marco", "M1 (a rota pronta, e testada)", "M1"),
                                      ("o brief explicado entre parênteses é o mesmo brief", "back-1 (a rota)", "back-1")):
        caso(f"antes de distribuir: {como}", depende(no_plano, no_quadro), "OK: o plano de tarefas com as nove partes.", sem=(diferente,))
    for como, no_plano, no_quadro in (("outro marco continua FALTA mesmo com nome", "M2 (a rota pronta)", "M1"),
                                      ("um marco a mais dentro dos parênteses continua FALTA", "M1 (e M2)", "M1"),
                                      ("um brief a mais dentro dos parênteses continua FALTA", "back-1 (e front-1)", "back-1")):
        caso(f"antes de distribuir: {como}", depende(no_plano, no_quadro), f"FALTA: {diferente}")
    # A etiqueta das regras (28/12): cada regra do produto tem um rótulo `R<número>`, e o relato do ataque o cita no endereço da linha.
    tres = {**da_dois, ".delta-11/regras/regras.md": "# Regras\n\n- R1. a lista\n- R2. a rota\n\n## R3. O dado guardado\nOs itens, gravados pela rota.\n",
            q2 + "plano-de-tarefas.md": da_dois[q2 + "plano-de-tarefas.md"].replace("2 de 2", "3 de 3")}
    cita = das_regras.replace("Percorridos: 2 de 2", "Percorri: regras/regras.md R3, o dado — nada\nPercorridos: 3 de 3")
    def atacado(relato_: str, produto: dict[str, str] = tres, plano_: str = do_plano) -> str:
        return antes({q2 + "linhas/destruidor-1.md": relato_, q2 + "linhas/destruidor-2.md": plano_}, "camada-2", produto)
    caso("rótulo: com cada regra rotulada e citada no endereço, não há FALTA", atacado(cita), "OK: o plano de tarefas com as nove partes.", sem=("FALTA",))
    caso("rótulo: uma linha qualquer no lugar da regra pulada, com a contagem certa, é FALTA que diz qual",
         atacado(cita.replace("regras/regras.md R2 — nada", "regras/regras.md, a entrada — nada")), "FALTA: no relato do ataque às regras, regra sem linha: R2 ")
    agrupado = cita.replace("regras.md R1 — nada", "regras.md R1, R2 — nada").replace("regras.md R2 — nada", "regras.md, a rota — nada")
    resposta = atacado(agrupado)
    resultados.append(("rótulo: juntar R1 e R2 num endereço e deixar o outro sem rótulo não cobre três regras em três linhas",
                       any(l.startswith("FALTA: no relato do ataque às regras") and re.search(r"\bR[12]\b", l) for l in resposta.splitlines()), resposta))
    caso("rótulo: o rótulo escrito só depois do travessão não vale",
         atacado(cita.replace("regras/regras.md R2 — nada", "regras/regras.md, a rota — R2 nada")), "regra sem linha: R2 ")
    caso("rótulo: a linha do ataque ao plano que cita a regra não cobre o ataque às regras",
         atacado(cita.replace("regras/regras.md R2 — nada", "regras/regras.md, a rota — nada"),
                 plano_=do_plano.replace("Percorridos: 10 de 10", "Percorri: regras/regras.md R2 — coberta\nPercorridos: 11 de 11")), "regra sem linha: R2 ")
    caso("rótulo: \"R1 a R3\" numa linha só conta as duas pontas, não o meio",
         atacado("# Linha de destruidor-1\n\nPercorri: regras/regras.md R1 a R3 — nada\nPercorridos: 1 de 1\n"), "regra sem linha: R2 ")
    def com_regras(texto: str) -> dict[str, str]:
        return {**tres, ".delta-11/regras/regras.md": texto}
    base_ = tres[".delta-11/regras/regras.md"]
    caso("rótulo: a regra sem rótulo é FALTA, com o começo dela e o próximo número livre",
         atacado(cita, com_regras(base_ + "\n**Combinado da rota** (dono: back-1): responde com a lista.\n")),
         "FALTA: nas regras do produto, 1 regra(s) sem rótulo: Combinado da rota", "o próximo livre é R4")
    caso("rótulo: o rótulo repetido é FALTA", atacado(cita, com_regras(base_.replace("R2. a rota", "R1. a rota"))), "FALTA: nas regras do produto, rótulo repetido: R1.")
    caso("rótulo: o exemplo em bloco de código não é regra",
         atacado(cita, com_regras(base_ + "\n```\n- um item de exemplo\n```\n")), "OK: o plano de tarefas com as nove partes.", sem=("sem rótulo",))
    raiz = montar_o_produto(base, "rotulo-antes-do-ataque", com_regras(base_.replace("## R3. O dado", "## O dado")))
    caso("rótulo: a conferência da Camada 2, que o CRONOS roda antes de chamar o Destruidor, já cobra o rótulo (sem cobrar o ataque)",
         "\n".join(conferencia.conferir(raiz, "camada-2")), "1 regra(s) sem rótulo: O dado guardado", sem=("regra sem linha",))
    def deve_a_dois(nome: str, mudancas: dict[str, str]) -> str:  # o produto que já está na Camada 3
        raiz_ = montar_o_produto(base, nome, {**tres, ".delta-11/quadro/camada-3/quadro.md": "# Quadro\n\nSituação: aberto\n",
                                              q2 + "linhas/destruidor-1.md": cita, **mudancas})
        return conferencia.dizer_o_que_devem([(n, f) for n, f in conferencia.camadas_que_devem(raiz_) if n == 2])
    caso("rótulo: o produto antigo, adiante da Camada 2 com regra sem rótulo, deve a Camada 2",
         deve_a_dois("rotulo-antigo", {".delta-11/regras/regras.md": "# Regras\n\n- a lista\n- a rota\n"}), "2 regra(s) sem rótulo")
    nova = {".delta-11/regras/regras.md": base_.replace("- R2. a rota\n", "- R2. a rota\n- R4. a regra que entrou depois\n")}
    caso("rótulo: a regra que entrou depois do ataque deve a Camada 2", deve_a_dois("rotulo-nova", nova), "regra sem linha: R4 ")
    caso("rótulo: a reconferência do Destruidor num quadro de cima paga a regra nova",
         deve_a_dois("rotulo-reconferida", {**nova, ".delta-11/quadro/camada-3/linhas/destruidor-9.md": "Percorri: regras/regras.md R4 — nada\n"}), "",
         sem=("regra sem linha", "sem rótulo"))
    relato = pronto[q + "linhas/destruidor-1.md"]
    caso("antes de distribuir: o relato do ataque com item ausente é FALTA", antes({q + "linhas/destruidor-1.md": relato.replace("10 de 10", "9 de 10")}),
         "FALTA: no relato do ataque (destruidor-1.md), item ausente: 9 de 10.")
    caso("antes de distribuir: o relato do ataque com endereço que não existe é FALTA",
         antes({q + "linhas/destruidor-1.md": relato.replace("Percorri: plano-de-tarefas.md parte 0", "Percorri: regras/nao-existe.md parte 0")}),
         "FALTA: no relato do ataque (destruidor-1.md), endereço que não existe: regras/nao-existe.md parte 0.")
    caso("antes de distribuir: o relato do ataque com contagem que não fecha é FALTA", antes({q + "linhas/destruidor-1.md": relato.replace("10 de 10", "12 de 12")}),
         "FALTA: no relato do ataque (destruidor-1.md), a contagem não fecha: 12 itens, e o programa conta 10 no plano")
    caso("antes de distribuir: a parte 8 que não cita um estado anterior é FALTA", antes({q + "plano-de-tarefas.md": plano.replace(" e camada-2.md", "")}),
         "FALTA: a parte 8 do plano não cita o estado anterior camada-2.md.", sem=("camada-1.md.",))
    caso("antes de distribuir: o item do \"Decidido não fazer\" sem a marca é FALTA", antes({".delta-11/estado/camada-1.md": "# Estado\n\n## Decidido não fazer\n\n- o pagamento\n"}),
         "FALTA: item do \"Decidido não fazer\" de camada-1.md sem a marca", sem=("camada-2.md sem a marca",))
    sem_modelo = antes({".delta-11/motor/modelos/plano-de-tarefas.md": None, ".delta-11/motor/modelos/brief.md": None, q + "briefs/back-1.md": "# Brief\n\n## Critério\n\n"})
    caso("antes de distribuir: sem os modelos do plano de tarefas e do brief, FALTA com o caminho, e nunca o OK das nove partes", sem_modelo,
         "FALTA: as partes do plano de tarefas não foram conferidas: falta o modelo .delta-11/motor/modelos/plano-de-tarefas.md.",
         "FALTA: as seções dos briefs não foram conferidas: falta o modelo .delta-11/motor/modelos/brief.md.", sem=("OK: o plano de tarefas com as nove partes.",))
    cortado = antes({".delta-11/motor/modelos/plano-de-tarefas.md": "## 1. Resultado\n", q + "plano-de-tarefas.md": "## 1. Resultado\n\nx\n"})
    caso("antes de distribuir: o modelo do plano de tarefas cortado é FALTA, e nunca o OK das nove partes", cortado,
         "FALTA: o modelo do plano de tarefas está incompleto (1 de 9 partes)", sem=("OK: o plano de tarefas com as nove partes.",))
    longo = pronto[q + "briefs/back-1.md"] + "palavra " * 3000
    for como, valores in (("sem `valores.json`", None), ("com `valores.json` quebrado", "{"), ("sem `brief_max`", '{"valores": {}}')):
        caso(f"antes de distribuir: {como}, o tamanho dos briefs é FALTA", antes({".delta-11/motor/valores.json": valores, q + "briefs/back-1.md": longo}),
             "FALTA: o tamanho dos briefs não foi conferido: falta `brief_max` em .delta-11/motor/valores.json.")
    trocado = plano.replace("| Combinado | Entre quem |", "| Acordo | Entre quem |").replace("| a rota em regras.md | back-1 |", "| a rota em regras.md | |")
    caso("antes de distribuir: a tabela com o cabeçalho trocado é FALTA, que diz que as linhas não foram conferidas", antes({q + "plano-de-tarefas.md": trocado}),
         "FALTA: a parte 3 do plano sem a tabela que começa por \"Combinado\": as linhas dela não foram conferidas.")
    raiz = montar_o_produto(base, "distribuir-com-entrega", pronto)
    escrever(raiz, "src/outro.js", "d\n")
    git(raiz, "add", "-A")
    git(raiz, "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "back-1: a rota\n\nEsteira: entrou")
    caso("antes de distribuir: os arquivos do brief contra os que a entrega mexeu de verdade saem INFORMA", "\n".join(conferencia.antes_de_distribuir(raiz, "camada-3"))
         if hasattr(conferencia, "antes_de_distribuir") else "sem a opção", "INFORMA: back-1: a entrega mexeu em src/outro.js; o brief tinha também src/api.js.")
    # 27/12 (conferente 1, achado 2): a reaberta que junta camadas é quadro de brief, pela lista única do segredos.py; o nome fora dela não é
    juntas = {k.replace("/camada-3/", "/camada-4-5-r1/"): v for k, v in pronto.items()}
    caso("antes de distribuir: a reaberta que junta camadas (camada-4-5-r1) é conferida, e nunca \"não existe\"", antes({}, "camada-4-5-r1", juntas),
         "OK: o plano de tarefas com as nove partes.", sem=("não existe", "não é um quadro de brief"))
    caso("antes de distribuir: o nome que não é de quadro de brief (auditoria-1, camada-4-5) diz isso, e não \"não existe\"",
         antes({}, "auditoria-1") + "\n" + antes({}, "camada-4-5"), "FALTA: auditoria-1 não é um quadro de brief", "FALTA: camada-4-5 não é um quadro de brief",
         sem=("não existe",))

    # ao fechar: pedido sem destino é FALTA; quebra do ataque sem destino também
    pedido = {q + "linhas/front-1.md": "# Linha de front-1\n\n## Avisos\n\nPARA CRONOS: o arquivo comum src/app.js\n"}
    raiz = montar_o_produto(base, "fechar-com-pedido", {**pronto, **pedido, q + "plano-de-tarefas.md": plano.replace("| consertado |", "| |")})
    fechado = "\n".join(conferencia.conferir(raiz, "camada-3"))
    caso("ao fechar: o pedido sem destino e a quebra do ataque sem destino são FALTA", fechado,
         "FALTA: `PARA CRONOS:` sem destino na tabela \"Pedidos dos agentes\": camada-3/linhas/front-1.md pediu \"o arquivo comum src/app.js\".",
         "FALTA: quebra do ataque sem destino na parte 8 do plano de tarefas")
    atendido = quadro_md + "| front-1 | o arquivo comum src/app.js | src/app.js | back-1 faz |\n"
    dois = {q + "linhas/front-1.md": pedido[q + "linhas/front-1.md"] + "PARA CRONOS: o outro pedido\n"}
    raiz = montar_o_produto(base, "fechar-atendido", {**pronto, **dois, q + "quadro.md": atendido})
    caso("ao fechar: o pedido com destino não é FALTA; o outro, sem destino, é", "\n".join(conferencia.conferir(raiz, "camada-3")),
         "pediu \"o outro pedido\".", sem=("pediu \"o arquivo comum",))
    pedaco = {q + "linhas/front-1.md": "# Linha de front-1\n\nPARA CRONOS: a tela\nPARA CRONOS: a tela de login e o cadastro\n",
              q + "quadro.md": quadro_md + "| front-1 | a tela | | back-1 faz |\n"}
    raiz = montar_o_produto(base, "fechar-pedaco", {**pronto, **pedaco})
    caso("ao fechar: o destino de um pedido não atende o outro da mesma linha que começa igual", "\n".join(conferencia.conferir(raiz, "camada-3")),
         "pediu \"a tela de login e o cadastro\".", sem=("pediu \"a tela\".",))
    sinais = {q + "linhas/front-1.md": "# Linha de front-1\n\nPARA CRONOS: trocar o C#\nPARA CRONOS: A tela de LOGIN.\n",
              q + "quadro.md": quadro_md + "| front-1 | trocar o C++ | | back-1 faz |\n| front-1 | a tela de login | | back-1 faz |\n"}
    raiz = montar_o_produto(base, "fechar-sinais", {**pronto, **sinais})
    caso("ao fechar: o destino de \"trocar o C++\" não atende \"trocar o C#\"; maiúscula e ponto não contam", "\n".join(conferencia.conferir(raiz, "camada-3")),
         "pediu \"trocar o C#\".", sem=("pediu \"A tela de LOGIN.\"",))
    comum_da_equipe = {**equipes, ".delta-11/quadro/funcionalidade-loja/linhas/loja-1.md": "# Linha de loja-1\n\nPARA CRONOS: o carrinho comum\nPARA CRONOS: o frete comum\n",
                       ".delta-11/quadro/camada-5/quadro.md": equipes[".delta-11/quadro/camada-5/quadro.md"] + "| loja-1 | o carrinho comum | src/comum.js | conta-1 faz |\n"}
    raiz = montar_o_produto(base, "fechar-comum-da-equipe", comum_da_equipe)
    caso("ao fechar: o pedido da equipe atendido na tabela do quadro da Camada 5 não é FALTA; o outro, sem destino, é", "\n".join(conferencia.conferir(raiz, "camada-5")),
         "funcionalidade-loja/linhas/loja-1.md pediu \"o frete comum\".", sem=("pediu \"o carrinho comum\"",))

    # o relógio: avisa o CRONOS na hora, e a leitura nova falha sozinha
    p = montar_o_produto(base, "relogio-do-cronos", pronto)
    ganchos = p / ".claude/hooks/delta-11"
    shutil.copytree(MOTOR / "ganchos", ganchos, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(MOTOR / "agentes" / "lugares.json", ganchos / "lugares.json")
    shutil.copytree(MOTOR / "sistemas", ganchos / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))  # a gaveta do sistema, ao lado dos ganchos
    registro = ganchos / "vivos" / "a1cronos3.json"
    avisados = ganchos / "vivos" / "pedidos" / "avisados.json"
    def gravar_o_registro(quadros: list[str]) -> None:
        registro.parent.mkdir(parents=True, exist_ok=True)
        registro.write_text(json.dumps({"agente": "a1cronos3", "quadro": "camada-3", "sessao": "esta-conversa", "pid": os.getpid(), "trabalhando": True,
                                        "inicio_da_vez": time.time() - 600, "quadros": quadros}), encoding="utf-8")
    def relogio(**extra) -> str:
        saida = subprocess.run([sys.executable, str(ganchos / "relogio.py"), "claude-code"], capture_output=True, text=True,
                              input=json.dumps({"agent_type": "cronos", "agent_id": "a1cronos3", "session_id": "esta-conversa", "cwd": str(p), **extra}),
                              env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout
        try:
            return json.loads(saida)["hookSpecificOutput"]["additionalContext"]
        except (ValueError, KeyError, TypeError):
            return saida
    gravar_o_registro([])
    linha = p / ".delta-11/quadro/camada-3/linhas/front-1.md"
    escrever(p, ".delta-11/quadro/camada-3/linhas/front-1.md", pedido[q + "linhas/front-1.md"])
    primeiro, segundo = relogio(), relogio()
    dito = "PARA CRONOS sem destino na tabela \"Pedidos dos agentes\": camada-3/linhas/front-1.md pediu \"o arquivo comum src/app.js\""
    caso("o relógio: o pedido novo com o CRONOS trabalhando sai no aviso, uma vez quando aparece", primeiro + "\n---\n" + segundo, dito)
    resultados[-1] = (resultados[-1][0], resultados[-1][1] and dito not in segundo and "Hora agora" in segundo, resultados[-1][2])
    def recuar(segundos: int) -> None:
        try:
            guardado = json.loads(avisados.read_text(encoding="utf-8"))
            avisados.write_text(json.dumps({c: v - segundos for c, v in guardado.items()}), encoding="utf-8")
        except (OSError, ValueError, AttributeError):
            pass
    recuar(300)
    cedo = relogio()
    caso("o relógio: o pedido parado não sai de novo antes de `pedido_parado_minutos` (300 segundos de 10 minutos)", cedo, "Hora agora", sem=(dito,))
    recuar(301)
    caso("o relógio: o pedido parado sai de novo a cada `pedido_parado_minutos` (601 segundos)", relogio(), dito)
    limites = montar_o_produto(base, "relogio-nos-limites", {**pronto, q + "linhas/front-1.md": "PARA CRONOS: a rota\n"})
    for depois, sai in ((0, True), (599, False), (600, True), (601, False), (1199, False), (1200, True)):  # a hora vai ao programa, sem esperar
        caso(f"o relógio: {depois} segundos depois do primeiro aviso, o pedido parado {'sai' if sai else 'não sai'} (`pedido_parado_minutos` de 10)",
             "\n".join(conferencia.avisos_ao_cronos(limites, ["camada-3"], {}, base / "limites-avisados.json", 1_000_000.0 + depois)),
             *(("pediu \"a rota\"",) if sai else ()), sem=(() if sai else ("pediu",)))
    try:  # o relógio de quem conduz uma equipe num produto ainda sem a pasta dos quadros: nada a avisar, e nada quebra
        sem_quadros = "\n".join(conferencia.avisos_ao_cronos(base / "sem-quadros", ["funcionalidade-loja"], {}, base / "sem-quadros.json", 1_000_000.0)) or "nada"
    except Exception as erro:
        sem_quadros = f"quebrou ({type(erro).__name__})"
    caso("o relógio: conduzir uma equipe sem a pasta dos quadros não quebra os avisos", sem_quadros, "nada")
    sem_valor = montar_o_produto(base, "relogio-sem-o-valor", {**pronto, q + "linhas/front-1.md": "PARA CRONOS: a rota\n", ".delta-11/motor/valores.json": '{"valores": {}}'})
    caso("o relógio: sem `pedido_parado_minutos`, o aviso diz que não vai se repetir",
         "\n".join(conferencia.avisos_ao_cronos(sem_valor, ["camada-3"], {}, base / "sem-valor-avisados.json", 1_000_000.0)),
         "pediu \"a rota\" (este aviso não vai se repetir: falta `pedido_parado_minutos` em .delta-11/motor/valores.json)")
    escrever(p, ".delta-11/quadro/camada-3/quadro.md", atendido)
    linha.write_text(pedido[q + "linhas/front-1.md"] + "PARA CRONOS: o outro pedido\n", encoding="utf-8")
    caso("o relógio: o pedido já atendido não sai; o outro, sem destino, sai", relogio(), "pediu \"o outro pedido\"", sem=("pediu \"o arquivo comum",))
    linha.write_text(pedido[q + "linhas/front-1.md"], encoding="utf-8")
    escrever(p, ".delta-11/quadro/camada-3/quadro.md", quadro_md + "| front-1 | o arquivo comum src/app.js | back-1 faz |\n")
    caso("o relógio: a linha malformada da tabela (colunas a menos) não é destino, e o pedido sai", relogio(), dito)
    escrever(p, ".delta-11/quadro/camada-3/quadro.md", quadro_md)
    linha.write_text("# Linha de front-1\n\nPARA CRONOS: a rota nova\nPARA CRONOS: o botão comum\nPARA CRONOS:\nPARA CRONOS: <o que pede>\n", encoding="utf-8")
    dois_pedidos = relogio()
    caso("o relógio: dois pedidos ao mesmo tempo saem os dois; o pedido vazio e o molde não", dois_pedidos, "pediu \"a rota nova\"", "pediu \"o botão comum\"",
         sem=("pediu \"\"", "pediu \"<o que pede>\""))
    escrever(p, ".delta-11/quadro/funcionalidade-loja/quadro.md", "# Quadro\n\nSituação: feita\n")
    escrever(p, ".delta-11/quadro/funcionalidade-loja/linhas/loja-1.md", "# Linha de loja-1\n\nPARA CRONOS: o carrinho comum\n")
    gravar_o_registro(["funcionalidade-loja"])
    caso("o relógio: o pedido em equipe já fechada sai, dizendo que ela fechou", relogio(),
         "funcionalidade-loja/linhas/loja-1.md pediu \"o carrinho comum\" (a equipe já fechou)")
    incompleto = p / ".delta-11/quadro/camada-3/briefs/novo-1.md"
    escrever(p, ".delta-11/quadro/camada-3/briefs/novo-1.md", pronto[q + "briefs/back-1.md"].replace(criterio, ""))
    gravado = relogio(hook_event_name="PostToolUse", tool_name="Write", tool_input={"file_path": str(incompleto), "content": "x"})
    escrever(p, ".delta-11/quadro/camada-3/briefs/novo-1.md", pronto[q + "briefs/back-1.md"])
    completo = relogio(hook_event_name="PostToolUse", tool_name="Write", tool_input={"file_path": str(incompleto), "content": "x"})
    caso("o relógio: o brief gravado com seção em branco sai no aviso (o aviso não impede o brief); o completo não sai", gravado + "\n---\n" + completo,
         "o brief camada-3/briefs/novo-1.md tem seção \"Critério\" em branco")
    resultados[-1] = (resultados[-1][0], resultados[-1][1] and "Hora agora" in completo and "tem seção" not in completo, resultados[-1][2])
    if (ganchos / "conferencia.py").exists():
        (ganchos / "conferencia.py").write_text("raise RuntimeError('quebrada')\n", encoding="utf-8")
    quebrada = relogio()
    avisados.write_text("{estragado", encoding="utf-8") if avisados.parent.is_dir() else None
    shutil.copy2(MOTOR / "ganchos" / "conferencia.py", ganchos / "conferencia.py")
    de_volta = relogio()
    caso("o relógio: a leitura nova falha sozinha (os outros avisos continuam), e o registro dos pedidos estragado não cala o aviso", quebrada + "\n---\n" + de_volta,
         "pediu \"o carrinho comum\"")
    resultados[-1] = (resultados[-1][0], resultados[-1][1] and "Hora agora" in quebrada and "Trabalho do time" in quebrada and "carrinho" not in quebrada, resultados[-1][2])
    escrever(p, ".delta-11/quadro/funcionalidade-loja/linhas/loja-1.md", "# Linha de loja-1\n\nPARA CRONOS: o cupom comum\nPARA CRONOS: o frete comum\n")  # pedidos novos: o já dito espera os 10 minutos
    escrever(p, ".delta-11/quadro/camada-5/quadro.md", "# Quadro\n\nSituação: aberto\n\n## Pedidos dos agentes\n\n| Linha de quem pediu | O que pediu | Arquivo comum, se for | Destino |\n"
             "|---|---|---|---|\n| loja-1 | o cupom comum | src/comum.js | conta-1 faz |\n")
    caso("o relógio: o pedido da equipe atendido na tabela do quadro da Camada 5 não sai; o outro, sem destino, sai", relogio(),
         "pediu \"o frete comum\"", sem=("pediu \"o cupom comum\"",))
    (p / ".delta-11/motor/modelos/brief.md").unlink()
    caso("o relógio: o brief gravado sem o modelo do brief sai no aviso, com o caminho do modelo",
         relogio(hook_event_name="PostToolUse", tool_name="Write", tool_input={"file_path": str(incompleto), "content": "x"}),
         "as seções do brief camada-3/briefs/novo-1.md não foram conferidas: falta o modelo .delta-11/motor/modelos/brief.md")
    return resultados


# 27/12, o ensaio das cinco equipes: o CRONOS terminou com `PARA CRONOS:` sem destino e o aviso nunca chegou a ele. Escritos antes do conserto,
# reprovando: o pedido em lista ("PARA CRONOS:" sozinho e os itens embaixo) e o pedido no meio da linha passam calados pela leitura, no quadro
# da camada e no da equipe, na conferência e no relógio; e nada barra o CRONOS que fecha a camada ou a equipe, ou a entrega ao Selador, com
# pedido sem destino (o FALTA do fechamento só aparece em `olhar conferencia`, que ninguém é obrigado a rodar).
def casos_do_pedido_que_nao_chegou(base: Path) -> list[tuple[str, bool, str]]:
    resultados: list[tuple[str, bool, str]] = []

    def caso(nome: str, saida: str, *esperados: str, sem: tuple[str, ...] = ()) -> None:
        resultados.append((nome, all(e in saida for e in esperados) and not any(s in saida for s in sem), saida))

    q5, qe = ".delta-11/quadro/camada-5/", ".delta-11/quadro/funcionalidade-cadastro/"
    pronto = {k.replace("camada-3", "camada-5"): v for k, v in produto_pronto_para_distribuir().items()}
    pronto[".delta-11/estado/camada-3.md"] = pronto[".delta-11/estado/camada-4.md"] = "# Estado\n\n## Decidido não fazer\n\n- nunca o pagamento\n"
    quadro_da_equipe = ("# Quadro\n\nSituação: aberto\n\n## Briefs\n\n| Brief | Território | Quem faz (linha) | Depende de | Começou | Acabou | Situação |\n"
                        "|---|---|---|---|---|---|---|\n| front-2 | src/ | front-2 | — | | | trabalhando |\n\n"
                        "## Pedidos dos agentes\n\n| Linha de quem pediu | O que pediu | Arquivo comum, se for | Destino |\n|---|---|---|---|\n")
    pronto[qe + "quadro.md"] = quadro_da_equipe
    em_lista = ("# Linha de front-2\n\n## Avisos\n\n- Testes passaram.\n\nPARA CRONOS:\n1. o papel do usuário vem de `role`, não de `roles[0]`\n"
                "2. a caixa Novo funil mostra o rótulo vazio\n3. o erro de carga não está no meu brief\n")
    no_meio = "# Linha de front-1\n\n## Avisos\n\n- Testes passaram; PARA CRONOS: falta a chave do mapa em src/comum.js\n"
    contador = iter(range(1000))

    def fechamento(linhas: dict[str, str]) -> str:
        raiz = montar_o_produto(base, f"pedido-que-nao-chegou-{next(contador)}", {**pronto, **linhas})
        return "\n".join(conferencia.conferir(raiz, "camada-5"))

    sem_destino = "FALTA: `PARA CRONOS:` sem destino na tabela \"Pedidos dos agentes\""
    texto = fechamento({q5 + "linhas/front-1.md": "# Linha de front-1\n\nPARA CRONOS: a rota comum\n", qe + "linhas/front-2.md": "# Linha de front-2\n\nPARA CRONOS: o botão comum\n"})
    caso("o pedido que não chegou (a prova da montagem): o pedido no começo da linha, no quadro da camada e no da equipe, já é FALTA no fechamento da Camada 5",
         texto, sem_destino + ": camada-5/linhas/front-1.md pediu \"a rota comum\"", "funcionalidade-cadastro/linhas/front-2.md pediu \"o botão comum\"")
    texto = fechamento({q5 + "linhas/front-2.md": em_lista})
    caso("o pedido que não chegou: o pedido em lista (`PARA CRONOS:` sozinho, os itens embaixo) num quadro de camada é FALTA no fechamento, com cada item",
         texto, sem_destino + ": camada-5/linhas/front-2.md", "o papel do usuário vem de `role`", "a caixa Novo funil", "o erro de carga")
    texto = fechamento({qe + "linhas/front-2.md": em_lista})
    caso("o pedido que não chegou: o pedido em lista num quadro de equipe (funcionalidade-*) é FALTA no fechamento da Camada 5, com cada item",
         texto, sem_destino + ": funcionalidade-cadastro/linhas/front-2.md", "o papel do usuário vem de `role`", "a caixa Novo funil", "o erro de carga")
    texto = fechamento({q5 + "linhas/front-1.md": no_meio})
    caso("o pedido que não chegou: o pedido no meio da linha (depois de outro texto) num quadro de camada é FALTA no fechamento",
         texto, sem_destino + ": camada-5/linhas/front-1.md pediu \"falta a chave do mapa em src/comum.js\"")
    texto = fechamento({qe + "linhas/front-1.md": no_meio})
    caso("o pedido que não chegou: o pedido no meio da linha num quadro de equipe é FALTA no fechamento da Camada 5",
         texto, sem_destino + ": funcionalidade-cadastro/linhas/front-1.md pediu \"falta a chave do mapa em src/comum.js\"")
    texto = fechamento({q5 + "linhas/front-2.md": "# Linha de front-2\n\nPARA CRONOS:\n\nPARA SELADOR: nada\n"})
    caso("o pedido que não chegou: o `PARA CRONOS:` vazio, sem itens embaixo, continua não sendo pedido (o caso antigo não muda)", texto, "OK", sem=(sem_destino,))

    # o relógio: o aviso na hora e a repetição a cada `pedido_parado_minutos`, para o pedido em lista e no meio da linha
    p = montar_o_produto(base, "pedido-que-nao-chegou-relogio", {**pronto, qe + "linhas/front-2.md": em_lista, q5 + "linhas/front-1.md": no_meio})
    ganchos = p / ".claude/hooks/delta-11"
    shutil.copytree(MOTOR / "ganchos", ganchos, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(MOTOR / "agentes" / "lugares.json", ganchos / "lugares.json")
    shutil.copytree(MOTOR / "sistemas", ganchos / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))
    (ganchos / "vivos").mkdir(parents=True, exist_ok=True)
    (ganchos / "vivos" / "a1cronos5.json").write_text(json.dumps({"agente": "a1cronos5", "quadro": "camada-5", "sessao": "esta-conversa", "pid": os.getpid(),
                                                                  "trabalhando": True, "inicio_da_vez": time.time() - 600, "quadros": ["funcionalidade-cadastro"]}),
                                                      encoding="utf-8")

    def gancho(programa: str, entrada: dict) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(ganchos / programa), "claude-code"], capture_output=True, text=True,
                              input=json.dumps({"agent_type": "cronos", "agent_id": "a1cronos5", "session_id": "esta-conversa", "cwd": str(p), **entrada}),
                              env={**os.environ, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")

    saida = gancho("relogio.py", {}).stdout
    try:
        aviso = json.loads(saida)["hookSpecificOutput"]["additionalContext"]
    except (ValueError, KeyError, TypeError):
        aviso = saida
    caso("o pedido que não chegou (a prova da montagem): o relógio deste CRONOS da Camada 5, que conduz a equipe, sai com a hora e o trabalho dos dois quadros",
         aviso, "Hora agora", "Trabalho do time em camada-5", "Trabalho do time em funcionalidade-cadastro")
    caso("o pedido que não chegou: o relógio avisa na hora o pedido em lista do quadro da equipe que o CRONOS da Camada 5 conduz", aviso,
         "Hora agora", "funcionalidade-cadastro/linhas/front-2.md pediu", "o papel do usuário vem de `role`")
    caso("o pedido que não chegou: o relógio avisa na hora o pedido no meio da linha do quadro da camada", aviso,
         "Hora agora", "camada-5/linhas/front-1.md pediu \"falta a chave do mapa em src/comum.js\"")
    ditos = []
    for depois in (0, 300, 600):
        ditos.append("\n".join(conferencia.avisos_ao_cronos(p, ["camada-5", "funcionalidade-cadastro"], {}, base / "pedido-que-nao-chegou-avisados.json",
                                                            2_000_000.0 + depois)))
    repete = ditos[0] + "\n---\n" + ditos[2]
    caso("o pedido que não chegou: o pedido em lista e o do meio da linha saem na hora e de novo com 600 segundos parados, e não antes", repete,
         "o papel do usuário vem de `role`", "falta a chave do mapa")
    resultados[-1] = (resultados[-1][0], resultados[-1][1] and all(t in ditos[2] for t in ("o papel do usuário", "falta a chave do mapa"))
                      and "pediu" not in ditos[1], resultados[-1][2] + "\n--- 300 s:\n" + ditos[1])

    # fechar com pedido sem destino é barrado: a trava, quando o CRONOS marca o quadro fechado ou chama o Selador
    def barrado(feito: subprocess.CompletedProcess) -> str:
        negou = feito.returncode == 2 or '"permissionDecision": "deny"' in feito.stdout
        return ("BARRADO: " if negou else f"LIBEROU (saiu {feito.returncode}): ") + feito.stderr + feito.stdout

    quadro5, quadroe = p / q5 / "quadro.md", p / qe / "quadro.md"
    marcar = lambda quadro, valor: gancho("trava.py", {"hook_event_name": "PreToolUse", "tool_name": "Edit",
                                                       "tool_input": {"file_path": str(quadro), "old_string": "Situação: aberto", "new_string": f"Situação: {valor}"}})
    reescrever = lambda quadro, valor: gancho("trava.py", {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {
        "file_path": str(quadro), "content": quadro.read_text(encoding="utf-8").replace("Situação: aberto", f"Situação: {valor}")}})
    selador = lambda: gancho("trava.py", {"hook_event_name": "PreToolUse", "tool_name": "Agent",
                                          "tool_input": {"subagent_type": "selador", "prompt": "Sele .delta-11/quadro/camada-5/.", "run_in_background": True}})
    escrever(p, q5 + "linhas/front-1.md", "# Linha de front-1\n\nPARA CRONOS: a rota comum\n")
    escrever(p, qe + "linhas/front-2.md", "# Linha de front-2\n\nPARA CRONOS: o botão comum\n")
    caso("o pedido que não chegou: o CRONOS que marca `Situação: feito` no quadro da camada (Edit) com pedido sem destino é barrado, e o motivo cita o pedido",
         barrado(marcar(quadro5, "feito")), "BARRADO", "PARA CRONOS", "a rota comum")
    caso("o pedido que não chegou: o CRONOS que reescreve o quadro da equipe com `Situação: feita` (Write) com pedido sem destino é barrado",
         barrado(reescrever(quadroe, "feita")), "BARRADO", "PARA CRONOS", "o botão comum")
    caso("o pedido que não chegou: o CRONOS que marca `Situação: feita` no quadro da equipe (Edit) com pedido sem destino é barrado",
         barrado(marcar(quadroe, "feita")), "BARRADO", "PARA CRONOS", "o botão comum")
    caso("o pedido que não chegou: o CRONOS que entrega a camada ao Selador com pedido sem destino (da camada ou da equipe) é barrado",
         barrado(selador()), "BARRADO", "PARA CRONOS", "a rota comum")
    escrever(p, q5 + "linhas/front-1.md", em_lista.replace("front-2", "front-1"))
    caso("o pedido que não chegou: o pedido em lista sem destino também barra o fechamento do quadro da camada",
         barrado(marcar(quadro5, "feito")), "BARRADO", "PARA CRONOS", "o papel do usuário vem de `role`")
    for rel in (q5 + "linhas/front-1.md", qe + "linhas/front-2.md"):
        (p / rel).unlink()
    caso("o pedido que não chegou: sem pedido sem destino, o CRONOS marca o quadro fechado e chama o Selador (a barreira não pega o resto)",
         barrado(marcar(quadro5, "feito")) + "\n" + barrado(marcar(quadroe, "feita")) + "\n" + barrado(selador()), "LIBEROU", sem=("BARRADO",))
    return resultados


def casos_das_reabertas(base: Path) -> list[tuple[str, bool, str]]:
    """A camada reaberta se numera a partir de 1, sem zero à frente (`camada-<N>-r<n>`), e a ordem entre as reabertas é a do número."""
    resultados: list[tuple[str, bool, str]] = []
    contador = [0]

    def novo() -> Path:
        contador[0] += 1
        raiz = base / f"reaberta-{contador[0]}"
        raiz.mkdir()
        return raiz

    def abrir(raiz: Path, nome: str) -> None:
        escrever(raiz, f".delta-11/quadro/{nome}/abertura.md", "# Abertura\n")

    def selar(raiz: Path, nome: str) -> None:
        escrever(raiz, f".delta-11/quadro/{nome}/selo.md", "SELADO\n")

    def caso(nome: str, certo: bool, detalhe: object = "") -> None:
        resultados.append((nome, certo, repr(detalhe)[:600]))

    # a ordem r9/r10: a reaberta mais nova da Camada 5 é a de número maior
    raiz = novo()
    for nome in ("camada-5", "camada-5-r9", "camada-5-r10", "funcionalidade-pagamentos"):
        abrir(raiz, nome)
    texto = "\n".join(conferencia.antes_de_distribuir(raiz, "funcionalidade-pagamentos"))
    caso("ordem das reabertas: a equipe olha o plano da `camada-5-r10`, não o da `camada-5-r9`", "camada-5-r10 sem o plano de tarefas" in texto, texto)

    for zero in ("r0", "r01"):
        raiz = novo()
        for nome in ("camada-5", f"camada-5-{zero}", "funcionalidade-pagamentos"):
            abrir(raiz, nome)
        texto = "\n".join(conferencia.antes_de_distribuir(raiz, "funcionalidade-pagamentos"))
        caso(f"{zero}: a equipe não toma `camada-5-{zero}` pela Camada 5", "camada-5 sem o plano de tarefas" in texto, texto)

        raiz = novo()
        selar(raiz, f"camada-7-{zero}")
        caso(f"{zero}: o selo de `camada-7-{zero}` não conta como produto lançado", not conferencia.setima_selada(raiz))

        caso(f"{zero}: `camada-4-5-{zero}` não é pasta junta que alcança a Camada 5", not conferencia.alcanca_a_quinta(f"camada-4-5-{zero}"))

        raiz = novo()
        achado = conferencia.conferir_o_laudo(raiz, f"camada-6-{zero}")
        caso(f"{zero}: o laudo não toma `camada-6-{zero}` por camada", achado == [], achado)

        raiz = novo()
        achado = conferencia.conferir_o_uso(raiz, f"camada-7-{zero}")
        caso(f"{zero}: a conferência do uso não toma `camada-7-{zero}` por camada", achado == [], achado)

        raiz = novo()
        abrir(raiz, f"camada-2-{zero}")
        abrir(raiz, "camada-3")
        achado = conferencia.de_cima_sem_selo(raiz, f"camada-2-{zero}")
        caso(f"{zero}: `camada-2-{zero}` não afrouxa a conferência das camadas de cima", achado == [], achado)

        raiz = novo()
        abrir(raiz, f"camada-5-{zero}")
        achado = conferencia.conferir(raiz, f"camada-5-{zero}")
        caso(f"{zero}: a conferência recusa o quadro `camada-5-{zero}` mesmo com a pasta lá",
             achado == [f"FALTA: o quadro camada-5-{zero} não existe em .delta-11/quadro/."], achado)

        raiz = novo()
        abrir(raiz, f"camada-3-{zero}")
        achado = conferencia.camadas_do_quadro(raiz)
        caso(f"{zero}: `camada-3-{zero}` não entra na lista das camadas do quadro", achado == {}, achado)

        raiz = novo()
        abrir(raiz, f"camada-2-{zero}")
        caso(f"{zero}: a pasta `camada-2-{zero}` não diz que a Camada 1 já passou", not conferencia.a_camada_1_ja_passou(raiz))

        raiz = novo()
        abrir(raiz, "camada-2")
        abrir(raiz, f"camada-1-{zero}")
        amostras = raiz / ".delta-11" / "luz" / "amostras"
        escrever(raiz, ".delta-11/luz/amostras/nova/package.json", "{}\n")
        depois = (raiz / f".delta-11/quadro/camada-1-{zero}/abertura.md").stat().st_mtime + 100
        os.utime(amostras / "nova" / "package.json", (depois, depois))
        direcoes, historia = conferencia.separar_as_direcoes(raiz, amostras, f"camada-1-{zero}", "")
        caso(f"{zero}: `camada-1-{zero}` não é Camada 1 reaberta para as direções de tela",
             [d.name for d in direcoes] == [] and [d.name for d in historia] == ["nova"], (direcoes, historia))

        raiz = novo()
        abrir(raiz, "funcionalidade-pagamentos")
        escrever(raiz, ".delta-11/quadro/funcionalidade-pagamentos/linhas/front-1.md", "PARA CRONOS: trocar o botão\n")
        escrever(raiz, f".delta-11/quadro/camada-5-{zero}/quadro.md",
                 "| Linha de quem pediu | O que pediu | Destino |\n|---|---|---|\n| front-1 | trocar o botão | feito |\n")
        achado = conferencia.pedidos_sem_destino(raiz, "funcionalidade-pagamentos")
        caso(f"{zero}: a tabela de `camada-5-{zero}` não dá destino ao pedido da equipe", len(achado) == 1, achado)
        raiz = novo()
        abrir(raiz, "funcionalidade-pagamentos")
        abrir(raiz, f"camada-5-{zero}")
        escrever(raiz, ".delta-11/quadro/funcionalidade-pagamentos/linhas/front-1.md", "PARA CRONOS: trocar o botão\n")
        achado = conferencia.ao_fechar(raiz, f"camada-5-{zero}")
        caso(f"{zero}: fechar `camada-5-{zero}` não puxa os pedidos das equipes", not any("funcionalidade-pagamentos" in l for l in achado), achado)

        raiz = novo()
        abrir(raiz, f"camada-2-{zero}")
        achado = conferencia.conferir_o_ataque(raiz, raiz / ".delta-11" / "quadro" / f"camada-2-{zero}", f"camada-2-{zero}", "", {})
        caso(f"{zero}: o ataque não toma `camada-2-{zero}` pela Camada 2", not any("na Camada 2" in l for l in achado), achado)

    # o outro lado: a reaberta certa (r1 e r10) continua valendo em cada um desses lugares
    for um in ("r1", "r10"):
        raiz = novo()
        selar(raiz, f"camada-7-{um}")
        abrir(raiz, f"camada-2-{um}")
        abrir(raiz, "camada-3")
        certo = (conferencia.setima_selada(raiz) and conferencia.alcanca_a_quinta(f"camada-4-5-{um}")
                 and conferencia.conferir_o_laudo(raiz, f"camada-6-{um}") != [] and conferencia.conferir_o_uso(raiz, f"camada-7-{um}") != []
                 and "camada-3" in conferencia.de_cima_sem_selo(raiz, f"camada-2-{um}") and conferencia.a_camada_1_ja_passou(raiz)
                 and f"camada-2-{um}" in conferencia.camadas_do_quadro(raiz).get(2, []))
        caso(f"{um}: a reaberta certa continua valendo na conferência", certo)

    # `pedido-<nome>` com `-r` no nome: o arquivo de estado é o do pedido inteiro, não o de `pedido`
    raiz = produto_de_mentira(novo())
    escrever(raiz, ".delta-11/quadro/pedido-rodape/abertura.md", "# Abertura\n")
    escrever(raiz, ".delta-11/estado/pedido-rodape.md", "Situação: andando\n")
    texto = "\n".join(conferencia.conferir(raiz, "pedido-rodape"))
    caso("estado: `pedido-rodape` lê estado/pedido-rodape.md", "INFORMA: arquivo de estado com" in texto, texto)

    raiz = novo()
    (raiz / ".delta-11" / "estado" / "pedido-rodape.md").mkdir(parents=True)  # no lugar do arquivo, uma pasta: não se abre em sistema nenhum
    fechados = conferencia.fechados_fora_do_quadro(raiz, "pedido-rodape")[0]
    caso("estado: o arquivo de estado do pedido que não se abre é dito", any(str(e.filename).endswith("pedido-rodape.md") for e in fechados), fechados)

    # a trava de texto: nenhum arquivo do motor volta a aceitar r0 ou r01, fora os dois que BARRAM (ali o padrão largo barra mais)
    frouxo = re.compile(r"-r\(?(?:\\d|\[0-9\])")
    largos_de_proposito = (r"camada-[1-7](?:-[1-7])+(?:-r\d+)?/.+", r'camada-2(?:-r\d+)?", nome) and camada_aberta')  # a trava barra a junta; a esteira obedece ao Parar do dono
    achados = [f"{a.relative_to(MOTOR).as_posix()}:{n}" for a in sorted([*MOTOR.rglob("*.py"), *MOTOR.rglob("*.html")]) if not a.name.startswith("testar-")
               for n, linha in enumerate(a.read_text(encoding="utf-8", errors="replace").splitlines(), 1)
               if frouxo.search(linha) and not any(x in linha for x in largos_de_proposito)]
    caso("o motor inteiro só reconhece a reaberta numerada a partir de 1", achados == [], achados)
    return resultados


def main() -> int:
    p = produto()
    linhas = conferencia.conferir(p, "camada-2")
    texto = "\n".join(linhas)
    conferir("a abertura e o tamanho são lidos", "OK: a abertura existe." in linhas and "tamanho na abertura: pequeno" in texto, texto)
    conferir("regras dentro do limite do pequeno: OK", "OK: regras do produto com 5 palavras (limite do pequeno: 20)." in linhas, texto)
    conferir("território sem arquivo é dito, sem virar falta", "ainda sem arquivo: vault dados/" in texto and "FALTA" not in texto, texto)
    conferir("só os relatos da camada contam (a da seguinte fica fora)", "1 ENTROU, 1 RECUSOU" in texto, texto)
    conferir("o teste vermelho plantado recusado é visto na Camada 2", "OK: a esteira recusou o teste vermelho plantado" in texto, texto)
    conferir("nada fora da esteira: OK", "OK: nada do produto ficou na pasta sem entrar pela esteira." in linhas, texto)
    conferir("sem FALTA, sai 0", conferencia.main(["camada-2"], p) == 0)
    escrever(p, ".delta-11/quadro/camada-2/quadro.md", "| regras | CRONOS | 2026-11-27 15:00 | 2026-11-27 15:05 | feito |\n"
             "| ataque | Destruidor | 2026-11-27 15:15 | 2026-11-27 15:25 | feito |\n")
    escrever(p, ".delta-11/quadro/camada-2/linhas/inspetor-1.md", "Devolver para correção: logica/x.py\n")
    escrever(p, ".delta-11/quadro/camada-2/linhas/selador-1.md", "Decisão: BLOQUEADO\n")
    texto = "\n".join(conferencia.conferir(p, "camada-2"))
    conferir("o gargalo: o passo mais longo vem primeiro", "passos mais longos (o gargalo): ataque (10 min); regras (5 min)" in texto, texto)
    conferir("o tempo entre passos aparece separado", "do primeiro passo ao último, 25 min; com algum passo do quadro em andamento, 15 min; entre passos" in texto
             and "10 min." in texto, texto)
    conferir("o retrabalho conta devolução do Inspetor e bloqueio do Selador", "1 devolução(ões) do Inspetor, 1 bloqueio(s) do Selador" in texto, texto)
    (p / ".delta-11/quadro/camada-2/linhas/inspetor-1.md").unlink(); (p / ".delta-11/quadro/camada-2/linhas/selador-1.md").unlink()
    escrever(p, ".delta-11/quadro/camada-2/quadro.md", "| a | b | 2026-11-27 15:05 | 2026-11-27 15:06 | feito |\n")

    escrever(p, ".delta-11/regras/regras.md", "palavra " * 30)
    escrever(p, "logica/novo.py", "y = 2\n")
    escrever(p, ".delta-11/quadro/camada-2/quadro.md", "| a | b | 2026-11-27 15:05 | | trabalhando |\n")
    texto = "\n".join(conferencia.conferir(p, "camada-2"))
    conferir("regras acima do limite: FALTA", "FALTA: regras do produto com 30 palavras (limite do pequeno: 20)." in texto, texto)
    conferir("arquivo do produto fora da esteira: FALTA, com o nome", "FALTA: produto na pasta sem entrar pela esteira: logica/novo.py." in texto, texto)
    conferir("linha do quadro ainda trabalhando: FALTA", "FALTA: 1 linha(s) do quadro ainda trabalhando." in texto, texto)
    conferir("com FALTA, sai 1", conferencia.main(["camada-2"], p) == 1)
    conferir("quadro que não existe: FALTA", conferencia.conferir(p, "camada-5")[0].startswith("FALTA"))
    conferir("nome de quadro estranho: FALTA, sem ler fora", conferencia.conferir(p, "../../etc")[0].startswith("FALTA"))

    (p / ".delta-11/esteira/shield-2026-11-27-151200-001.log").unlink()
    texto = "\n".join(conferencia.conferir(p, "camada-2"))
    conferir("sem o teste vermelho recusado, a Camada 2 tem FALTA", "FALTA: nenhum relato desta camada mostra a esteira recusando o teste vermelho plantado." in texto, texto)

    with tempfile.TemporaryDirectory() as pasta_dos_casos_novos:
        base = Path(pasta_dos_casos_novos).resolve()
        for nome, certo, saida in casos_dos_sinais_no_pedido(base):
            conferir(nome, certo, saida)
        for nome, certo, saida in casos_da_conferencia(base) + amendment_cases(base) + casos_da_experiencia(base) + casos_das_funcionalidades(base) + casos_das_pecas_do_visual(base) + casos_do_sorteio(base) + casos_das_colecoes_antigas(base) + casos_da_contagem_de_devolucoes(base) + casos_do_curador(base) + casos_do_recorte(base) + casos_do_selo_das_copias(base) + casos_das_quatro_regras(base) + casos_das_equipes(base) + casos_do_laudo(base) + casos_do_uso(base) + casos_do_que_falhou_depois_do_commit(base) + casos_dos_avisos_automaticos(base) + casos_do_pedido_que_nao_chegou(base) + casos_das_reabertas(base):  # 27/12 (e); Tarefa 7; o pedido que não chegou
            conferir(nome, certo, " | ".join(saida.strip().splitlines()[-8:]))

    if erros:
        print(f"PULSO DA CONFERÊNCIA FALHOU — {len(erros)}: " + "; ".join(erros))
        return 1
    print("PULSO DA CONFERÊNCIA OK — o programa vê o tamanho das regras, os territórios, a esteira da camada, o teste vermelho recusado, "
          "o que ficou fora da esteira, o quadro parado, o rascunho e a comparação do estado, o PESOU MAIS, os tamanhos, o \"sem depois\", a Experiência de um produto com tela (as direções da Camada 1, as tarefas e o fluxo, as telas marcadas no código, o telas.json, as fotos da última versão, os cliques, o sorteio de cada direção, as fotos e as notas da avaliação, a regra nova valendo inteira e as camadas que já passaram conferidas pelas regras de agora), as peças cruas do navegador e a barra de rolagem do produto, os motivos repetidos e o caderno de lições (o curador do produto), o recorte do fruto das 7 camadas, o laudo de segurança que o selo da 6 e o da 7 esperam e os avisos automáticos ao CRONOS (o brief incompleto, o pedido sem destino, o que falta antes de distribuir e o fechamento).")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
