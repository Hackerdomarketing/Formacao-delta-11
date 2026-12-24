#!/usr/bin/env python3
"""Pulso da conferência por programa (ganchos/conferencia.py): num produto de mentira, cada verificação acerta o que vê.

Roda: python3 -I 03-motor/ferramentas/testar-conferencia.py   (sai 0 se todos os casos acertam)
"""
from __future__ import annotations

import shutil
import atexit
import importlib.util
import random
import subprocess
import sys
import tempfile
from pathlib import Path

MOTOR = Path(__file__).resolve().parent.parent
especificacao = importlib.util.spec_from_file_location("conferencia", MOTOR / "ganchos" / "conferencia.py")
conferencia = importlib.util.module_from_spec(especificacao)
especificacao.loader.exec_module(conferencia)

erros: list[str] = []


def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
    print(("  ok — " if certo else "  ERRADO — ") + nome + ("" if certo else f" ({detalhe})"))
    if not certo:
        erros.append(nome)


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
    escrever(raiz, ".delta-11/esteira/back-2026-11-27-151000-001.log", "ENTROU\n")
    escrever(raiz, ".delta-11/esteira/shield-2026-11-27-151200-001.log", "RECUSOU: teste vermelho: FAILED\n")
    escrever(raiz, ".delta-11/esteira/front-2026-11-27-161000-001.log", "ENTROU\n")  # já é da Camada 3
    subprocess.run(["git", "-C", str(raiz), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(raiz), "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "x"], check=True)
    return raiz



# Os casos do arquivo de estado e do teste do fruto: o rascunho do estado, a comparação do estado com o quadro, o PESOU MAIS,
# os tamanhos (FALTA), o "sem depois" (só aviso) e o recorte do teste do fruto (`olhar fruto <N>`) para as 7 camadas.
import datetime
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


def produto_de_mentira(base: Path) -> Path:
    raiz = base / "produto"
    raiz.mkdir()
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

    # 24/12: a camada reaberta lia o arquivo de estado da original e dava OK antes de o estado da reabertura existir.
    escrever(raiz, ".delta-11/quadro/camada-2-r3/abertura.md", "# Abertura\n\nAberta: 2026-11-28 09:00. Tamanho: pequeno.\n")
    do_original = raiz / ".delta-11/estado/camada-2.md"
    antes_da_reabertura = datetime.datetime(2026, 11, 27, 18, 0).timestamp()
    os.utime(do_original, (antes_da_reabertura, antes_da_reabertura))
    _, saida = rodar_a_conferencia(raiz, "camada-2-r3")
    certo = ("OK: o arquivo de estado" not in saida and "FALTA: o arquivo de estado" not in saida
             and "INFORMA: a camada-2-r3 ainda não tem arquivo de estado (camada-2.md é de antes desta reabertura e não conta)." in saida)
    resultados.append(("a camada reaberta sem o estado dela: o da original, de antes da reabertura, não dá OK", certo, saida))
    escrever(raiz, ".delta-11/estado/camada-2-r3.md", "# Estado da reabertura\nCritério da próxima: a Luz\nAssinado: Documentador\n")
    _, saida = rodar_a_conferencia(raiz, "camada-2-r3")
    certo = "FALTA: o arquivo de estado sem o decidido não fazer" in saida and "OK: o arquivo de estado tem a assinatura do Documentador" in saida and "ainda não tem" not in saida
    resultados.append(("a camada reaberta com o estado dela: é ele que se confere, mesmo com o da original completo", certo, saida))
    (raiz / ".delta-11/estado/camada-2-r3.md").unlink()
    os.utime(do_original)  # o Documentador reescreveu o arquivo da camada depois de a reabertura abrir, sem criar outro
    _, saida = rodar_a_conferencia(raiz, "camada-2-r3")
    resultados.append(("o estado da camada reescrito depois de a reabertura abrir vale para ela", "OK: o arquivo de estado tem o decidido não fazer" in saida, saida))
    _, saida = rodar_a_conferencia(raiz, "camada-2")
    resultados.append(("a camada original segue lendo o estado dela", "OK: o arquivo de estado tem o decidido não fazer" in saida, saida))
    shutil.rmtree(raiz / ".delta-11/quadro/camada-2-r3")

    escrever(raiz, ".delta-11/quadro/camada-1/linhas/cronos-1.md", "pouco\n")
    escrever(raiz, ".delta-11/quadro/camada-2/linhas/cronos-1.md", " ".join(["palavra"] * 80) + "\n")
    _, saida = rodar_a_conferencia(raiz, "camada-2")
    resultados.append(("a camada que escreveu mais texto de processo que a anterior recebe o PESOU MAIS (só informa)", "INFORMA: PESOU MAIS" in saida, saida))

    escrever(raiz, ".delta-11/luz.md", " ".join(["luz"] * 40) + "\n")
    escrever(raiz, ".delta-11/regras/codigo.md", " ".join(["regra"] * 520) + "\n")
    escrever(raiz, ".delta-11/quadro/camada-2/briefs/front-1.md", " ".join(["ordem"] * 30) + "\n")
    codigo, saida = rodar_a_conferencia(raiz, "camada-2")
    certo = (codigo == 1 and "FALTA: a Luz com 40 palavras" in saida and "FALTA: as regras do produto com 520 palavras (limite `regras_produto_max`: 500)" in saida
             and "FALTA: brief acima de `brief_max`" in saida and "front-1.md" in saida)
    resultados.append(("a Luz, as regras e o brief acima do limite saem FALTA, e a conferência termina com erro", certo, saida))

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
        for nome, certo, saida in casos_da_conferencia(base) + casos_da_experiencia(base) + casos_das_pecas_do_visual(base) + casos_do_sorteio(base) + casos_das_colecoes_antigas(base) + casos_da_contagem_de_devolucoes(base) + casos_do_curador(base) + casos_do_recorte(base) + casos_do_selo_das_copias(base):
            conferir(nome, certo, " | ".join(saida.strip().splitlines()[-8:]))

    if erros:
        print(f"PULSO DA CONFERÊNCIA FALHOU — {len(erros)}: " + "; ".join(erros))
        return 1
    print("PULSO DA CONFERÊNCIA OK — o programa vê o tamanho das regras, os territórios, a esteira da camada, o teste vermelho recusado, "
          "o que ficou fora da esteira, o quadro parado, o rascunho e a comparação do estado, o PESOU MAIS, os tamanhos, o \"sem depois\", a Experiência de um produto com tela (as direções da Camada 1, as tarefas e o fluxo, as telas marcadas no código, o telas.json, as fotos da última versão, os cliques, o sorteio de cada direção, as fotos e as notas da avaliação, a regra nova valendo inteira e as camadas que já passaram conferidas pelas regras de agora), as peças cruas do navegador e a barra de rolagem do produto, os motivos repetidos e o caderno de lições (o curador do produto) e o recorte do fruto das 7 camadas.")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
