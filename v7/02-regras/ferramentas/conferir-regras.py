#!/usr/bin/env python3
"""Vigia das regras do Delta-11 v7: um fato, um lugar.

O que ele trava, e o que não pega, está em fontes/principios.md ("O vigia das regras").
Os nomes de projeto vêm de fora do Delta-11: o registro de projetos da máquina e ~/.delta-11-nomes-de-projeto.txt.
Uso: python3 conferir-regras.py      (o pulso deste vigia é testar-vigia.py)
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import sys
import tempfile
import unicodedata
from itertools import combinations
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTES = RAIZ / "fontes"
PAGINAS = RAIZ / "paginas"
MODELOS = RAIZ / "modelos"
V7 = RAIZ.parent
MOTOR = V7 / "03-motor"
# O que os agentes leem além das páginas: o motor acrescenta estes textos a cada agente e os leva à pasta do produto.
TEXTOS_DO_MOTOR = ["lugares.md", "rotas.md", "agentes.md", "corpo-do-leitor-do-teste.md", "porta-de-entrada/CLAUDE.md"]
# Tabelas que repetem de propósito dentro de si (uma linha por território, por lugar, por rota): só a repetição com outro arquivo conta.
SEM_CONFERIR_REPETICAO = {"agentes.md", "lugares.md", "rotas.md"}
FONTES_PARA_QUEM_MANTEM = {"principios.md", "leis-do-processo.md"}
# As palavras proibidas: conferidas por este programa (saíram do texto do núcleo em 2026-11-28). A única saída é o "decidido não fazer".
PALAVRAS_PROIBIDAS = ("lacuna", "dívida", "ressalva", "pendência", "pendente", "backlog", "próximo ciclo", "para depois", "pra depois", "mais tarde",
                      "adiado", "adiada", "adiar", "adiamento", "em aberto", "por enquanto", "futuramente")
# O descuido honesto de adiar com outras palavras.
MARCAS_DE_ADIAR = re.compile(r"\badi(?!ant)[aoe]\w*|\bprovisori\w*|\btemporariamente\b|\ba definir\b|\bficam? para a proxima\b"
                             r"|\bposteriormente\b|\boportunamente\b|\b(?:em|n)outro momento\b|\boutra hora\b|\bquando der\b|\bmais pra frente\b"
                             r"|\betapa seguinte\b|\bversao futura\b|\bitem a fazer\b|\bpr[ao] uma proxima\b|\bposterg\w*"
                             r"|\bassim que possivel\b|\bficou faltando\b|\bnum segundo momento\b|\bfica\w* de lado\b|\bvira tarefa d[ao] proxim\w*"
                             r"|\bdeix\w* para (?:a|o) (?:proxim\w*|(?:camada|rodada|fase|etapa|ciclo) seguinte)\b")
FORMATO_VALOR = re.compile(r"^- `([a-z_]+)`: (\d+) (\S+) — .+$")
INCLUI = re.compile(r"^<!-- inclui: .*? -->\s*$", re.MULTILINE)
CARACTERES_PERMITIDOS = set("—–“”‘’·→÷×…≠≤≥")
PARA_QUEM_MANTEM = "(para quem mantém o Delta-11"
LUGARES = {"00-plano-camada-2.md", "fontes", "paginas", "ferramentas", "registro", "modelos"}
FERRAMENTAS = {"conferir-regras.py", "gerar-paginas.py", "testar-vigia.py", "rodar-pulsos.py", "testar-rodar-pulsos.py",
               "ganchos/pre-commit", "ganchos/pre-merge-commit", "ganchos/pre-push"}
MARCA_DO_REGISTRO = "> REGISTRO: versão antiga"
NAO_VALE = "Não vale"


def conferir_lugares(falhas: list[str]) -> None:
    """Regra fora do lugar: uma cópia solta de página ou fonte seria a mesma regra em dois lugares."""
    solto = lambda p: p.name == ".DS_Store" and p.is_file()
    for item in sorted(RAIZ.parent.iterdir()):
        if not (re.match(r"^\d\d-", item.name) or solto(item)):
            falhas.append(f"fora do lugar: {item.name} ao lado da pasta das regras (só arquivos e pastas numerados das camadas)")
    for item in sorted(RAIZ.iterdir()):
        if item.name not in LUGARES and not solto(item):
            falhas.append(f"fora do lugar: {item.relative_to(RAIZ)} (só valem {', '.join(sorted(LUGARES))})")
    papeis = {p.name for p in (FONTES / "papeis").glob("*.md")}
    for p in sorted((RAIZ / "paginas").iterdir()):
        if not (solto(p) or (p.is_file() and p.name in papeis)):
            falhas.append(f"fora do lugar: {p.relative_to(RAIZ)} em paginas/ (só a página de cada papel)")
    for p in sorted((RAIZ / "ferramentas").rglob("*")):
        rel = p.relative_to(RAIZ / "ferramentas").as_posix()
        if p.is_file() and "__pycache__" not in p.parts and not solto(p) and rel not in FERRAMENTAS:
            falhas.append(f"fora do lugar: ferramentas/{rel} (ferramenta desconhecida)")
    for p in sorted((RAIZ / "registro").rglob("*") if (RAIZ / "registro").is_dir() else []):  # sem a pasta, nada a conferir
        if p.is_file() and not solto(p):
            primeira = p.read_text(encoding="utf-8", errors="ignore").split("\n", 1)[0]
            if not (primeira.startswith(MARCA_DO_REGISTRO) and NAO_VALE in primeira):
                falhas.append(f"{p.relative_to(RAIZ)}: registro tem de dizer que não vale na primeira linha")


def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", sem_acento.lower())


def sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def ler_valores(falhas: list[str]) -> dict[str, tuple[int, str]]:
    valores = {}
    for n, linha in enumerate((FONTES / "valores.md").read_text(encoding="utf-8").splitlines(), 1):
        if not linha.startswith("- "):
            continue
        m = FORMATO_VALOR.match(linha)
        if not m:
            falhas.append(f"valores.md:{n} fora do formato \"- `chave`: N unidade — o que mede\": {linha.strip()}")
            continue
        if m.group(1) in valores:
            falhas.append(f"valores.md:{n} repete o valor `{m.group(1)}` (um valor, um lugar)")
        valores[m.group(1)] = (int(m.group(2)), m.group(3))
    return valores


def conferir_numeros(textos: dict[Path, str], valores: dict[str, tuple[int, str]], falhas: list[str]) -> None:
    """Um limite conferido por programa mora em valores.md e não aparece com outro valor em nenhuma página: numa linha que cita
    `nome`, um número com a unidade desse limite tem de ser o número de valores.md (decisão de 2026-11-28: sai a obrigação de todo
    número estar em valores.md)."""
    for p, t in textos.items():
        if p.name == "valores.md":
            continue
        for n, linha in enumerate(t.splitlines(), 1):
            for nome, (numero, unidade) in valores.items():
                if f"`{nome}`" not in linha:
                    continue
                for achado in re.finditer(rf"(?<![\w.,])(\d+)\s*{re.escape(unidade)}\b", linha):
                    if int(achado.group(1)) != numero:
                        falhas.append(f"`{nome}` aparece com outro valor em {nome_de(p)}:{n}: \"{achado.group(0)}\" (em valores.md: {numero} {unidade})")


def palavras_de(texto: str) -> list[str]:
    # Um endereço ou um comando entre crases (`.delta-11/licoes.md`, `sh esteira ... --copia ...`) é referência, não
    # conteúdo de regra: não conta como repetição.
    sem_enderecos = re.sub(r"`[^`\n]*(?:/|\s--)[^`\n]*`", " ", INCLUI.sub(" ", texto))
    return re.findall(r"[a-z0-9]+", sem_acento(sem_enderecos))


def conferir_repeticoes(textos: dict[Path, str], tamanho: int, falhas: list[str]) -> None:
    sequencias = {}
    for p, t in textos.items():
        ps = palavras_de(t)
        vistas: set[str] = set()
        for i in range(len(ps) - tamanho + 1):
            trecho = " ".join(ps[i:i + tamanho])
            if trecho in vistas and p.name not in SEM_CONFERIR_REPETICAO:
                falhas.append(f"mesmo texto duas vezes em {nome_de(p)}: \"{trecho}…\"")
                break
            vistas.add(trecho)
        sequencias[p] = vistas
    for a, b in combinations(sorted(sequencias), 2):
        if "montar-agentes.py" in {a.name, b.name} and {a.name, b.name} & {"lugares.md", "rotas.md", "agentes.md"}:
            continue  # o montador resume de propósito, para cada agente, as tabelas dos lugares, das rotas e dos agentes
        comuns = sorted(sequencias[a] & sequencias[b])
        if comuns:
            falhas.append(f"mesmo texto em {nome_de(a)} e {nome_de(b)} ({len(comuns)} trecho(s)): \"{comuns[0]}…\"")


def nomes_de_projeto() -> list[str]:
    nomes: set[str] = set()
    registro = Path(os.environ.get("DELTA11_REGISTRY", Path.home() / ".delta-11-registry.json"))
    try:
        for caminho in json.loads(registro.read_text(encoding="utf-8")).get("projects", []):
            pasta = Path(str(caminho))
            nome = pasta.parent.name if normalizar(pasta.name).startswith("formacaodelta") else pasta.name
            nomes.add(nome)
    except (OSError, ValueError):
        pass
    for arquivo in [Path.home() / ".delta-11-nomes-de-projeto.txt", os.environ.get("DELTA11_NOMES_ARQUIVO")]:
        if arquivo and Path(arquivo).is_file():
            nomes |= {l.strip() for l in Path(arquivo).read_text(encoding="utf-8").splitlines() if l.strip()}
    formas: set[str] = set()
    for nome in nomes:
        inteiro = normalizar(nome)
        if len(inteiro) >= 4:
            formas.add(inteiro)
            if inteiro.endswith("s") and len(inteiro) >= 7:
                formas.add(inteiro[:-1])
        partes = [normalizar(x) for x in re.split(r"[^\w]+", nome) if normalizar(x)]
        for i in range(len(partes)):
            for j in range(i + 2, len(partes) + 1):
                trecho = "".join(partes[i:j])
                if len(trecho) >= 8:
                    formas.add(trecho)
    return sorted(formas)


NUMERO_POR_LETRA = str.maketrans("4310572@6$", "aeiostzags")


def sem_dobra(texto: str) -> str:
    return re.sub(r"(.)\1+", r"\1", texto)


def conferir_nomes(falhas: list[str]) -> bool:
    """Em todo o v7 (regras, Luz, estados e motor): o nome inteiro, com número ou símbolo no lugar de letra, com letra dobrada."""
    formas = nomes_de_projeto()
    arquivos = [p for p in sorted(V7.rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    for p in arquivos:
        bruto = p.read_bytes()
        if b"\0" in bruto:
            continue
        cru = bruto.decode("utf-8", errors="ignore")
        texto = normalizar(cru)
        trocado = sem_dobra(normalizar(sem_acento(cru).translate(NUMERO_POR_LETRA)))
        palavras = {sem_dobra(normalizar(w)) for w in re.findall(r"[\w@$]+", sem_acento(cru).translate(NUMERO_POR_LETRA))}
        for forma in formas:
            limpa = sem_dobra(forma.translate(NUMERO_POR_LETRA))
            achou = (forma in palavras or limpa in palavras) if len(forma) <= 5 else (forma in texto or limpa in trocado)
            if achou:
                falhas.append(f"nome de projeto ('{forma}') em {p.relative_to(V7)}")
    return bool(formas)


def conferir_caracteres(textos: dict[Path, str], falhas: list[str]) -> None:
    for p, t in textos.items():
        for n, linha in enumerate(t.splitlines(), 1):
            for c in linha:
                if ord(c) < 128 or ("À" <= c <= "ÿ" and c not in "×÷") or c in CARACTERES_PERMITIDOS:
                    continue
                falhas.append(f"caractere estranho (U+{ord(c):04X}) em {nome_de(p)}:{n}")
                break


def conferir_proibidas(textos: dict[Path, str], falhas: list[str]) -> None:
    proibidas = [sem_acento(palavra) for palavra in PALAVRAS_PROIBIDAS]
    for p, t in textos.items():
        if p == MODELOS / "preparacao-da-camada.md":
            # Só a citação literal do passo 11, uma vez, antes de tirar os acentos.
            t = t.replace('"nenhuma decisão em aberto que afete a camada;"', '""', 1)
        for n, linha in enumerate(t.splitlines(), 1):
            limpa = sem_acento(linha)
            for palavra in proibidas:
                if re.search(rf"\b{re.escape(palavra)}s?\b", limpa):
                    falhas.append(f"palavra proibida '{palavra}' em {nome_de(p)}:{n}")
            if re.search(r"\b(TODO|FIXME|TBD|A FAZER)\b", linha):
                falhas.append(f"marca de adiar (TODO/FIXME/TBD/A FAZER) em {nome_de(p)}:{n}")
            m = MARCAS_DE_ADIAR.search(limpa)
            if m and p.name.startswith("01-luz") and m.group(0) == "num segundo momento":
                m = None  # na Luz, o texto do dono, é o público de depois (os alunos), não trabalho empurrado
            if m:
                falhas.append(f"palavra proibida (jeito de adiar: '{m.group(0)}') em {nome_de(p)}:{n}")


def conferir_paginas(valores: dict[str, tuple[int, str]], falhas: list[str]) -> None:
    spec = importlib.util.spec_from_file_location("gerar", Path(__file__).with_name("gerar-paginas.py"))
    gerar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gerar)
    incluidas_por_alguem = {"nucleo.md", "conducao.md", "valores.md"}
    for papel in sorted((FONTES / "papeis").glob("*.md")):
        lista = gerar.inclusoes(papel.read_text(encoding="utf-8"))
        if len(lista) != len(set(lista)):
            falhas.append(f"{papel.relative_to(RAIZ)} inclui a mesma fonte duas vezes")
        for extra in lista:
            incluidas_por_alguem.add(extra)
            if not (FONTES / extra).is_file():
                falhas.append(f"{papel.relative_to(RAIZ)} inclui '{extra}', que não existe em fontes/")
    for fonte in sorted(FONTES.glob("*")):
        if fonte.is_file() and fonte.name not in incluidas_por_alguem:
            primeira = fonte.read_text(encoding="utf-8", errors="ignore").splitlines()[:1]
            if not (fonte.suffix == ".md" and primeira and PARA_QUEM_MANTEM in primeira[0]):
                falhas.append(f"fonte {fonte.name} não entra em página nenhuma e não diz '{PARA_QUEM_MANTEM}…' na primeira linha")
            elif fonte.name not in FONTES_PARA_QUEM_MANTEM:
                falhas.append(f"fonte {fonte.name} diz ser para quem mantém, mas não está na lista combinada ({', '.join(sorted(FONTES_PARA_QUEM_MANTEM))}): uma regra de papel escondida")
    nucleo = gerar.com_valores((FONTES / "nucleo.md").read_text(encoding="utf-8").strip())
    try:
        with tempfile.TemporaryDirectory() as tmp:
            esperadas = gerar.gerar(Path(tmp))
    except OSError as erro:
        falhas.append(f"o gerador não conseguiu montar as páginas: {erro}")
        return
    atuais = {p.name: p.read_text(encoding="utf-8") for p in PAGINAS.glob("*.md")}
    for nome, texto in esperadas.items():
        if atuais.get(nome) != texto:
            falhas.append(f"página desatualizada ou ausente: paginas/{nome} (rode gerar-paginas.py)")
    for nome in sorted(set(atuais) - set(esperadas)):
        falhas.append(f"página sem fonte: paginas/{nome}")

    por_pagina = valores.get("palavras_por_pagina", (500, ""))[0]
    limite = valores.get("pagina_papel_max", (4, ""))[0] * por_pagina
    brief, leitura = valores.get("brief_max", (0, ""))[0], valores.get("leitura_max", (0, ""))[0]
    for nome, texto in esperadas.items():
        palavras = len(texto.split())
        # O ATLAS não tem teto de palavras; o CRONOS tem o dele, em palavras.
        limite_dela = valores.get("pagina_cronos_max", (limite, ""))[0] if nome == "CRONOS.md" else limite
        if palavras > limite_dela and nome != "ATLAS.md":
            falhas.append(f"página {nome} com {palavras} palavras (limite {limite_dela})")
        papel = (FONTES / "papeis" / nome).read_text(encoding="utf-8")
        incluidas = {"nucleo.md", "valores.md", *gerar.inclusoes(papel)}
        if "construtor.md" in incluidas and palavras / por_pagina + brief > leitura:
            falhas.append(f"página {nome} ({palavras / por_pagina:.1f} páginas) + brief_max ({brief}) passa de leitura_max ({leitura})")
        # A página de um Construtor tem o teto dela, em palavras.
        do_construtor = valores.get("pagina_construtor_max", (por_pagina, ""))[0]
        if "construtor.md" in incluidas and palavras > do_construtor:
            falhas.append(f"página {nome} excede uma página de construtor ({palavras} palavras; limite {do_construtor})")
        if "construtor.md" not in incluidas and nucleo not in texto:
            falhas.append(f"página {nome} sem o núcleo inteiro")
        corpo = texto.replace(gerar.CABECALHO, "")
        regras = {p.name.lower() for p in FONTES.rglob("*.md")} | ({p.name.lower() for p in MODELOS.rglob("*.md")} if MODELOS.is_dir() else set())
        for caminho, citado in sorted({(c[0].lower(), c[1].lower()) for c in re.findall(r"(?<![\w.-])((?:[\w.-]+/)*)([\w-]+\.(?:md|py|json|ya?ml|sh|txt))\b", corpo, re.IGNORECASE)}):
            if caminho.startswith((".delta-11/", ".claude/")):
                continue  # endereço na pasta do produto, não regra
            if caminho and citado not in regras:
                continue  # ferramenta ou outro arquivo citado pelo caminho (ex.: ferramentas/conferir-regras.py)
            if citado not in incluidas:
                falhas.append(f"página {nome} cita '{caminho}{citado}', que não está dentro dela")


def ler_fontes(falhas: list[str]) -> dict[Path, str]:
    textos = {}
    for p in sorted(FONTES.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        rel = p.relative_to(FONTES)
        if p.suffix != ".md" or (len(rel.parts) > 1 and rel.parts[0] != "papeis") or len(rel.parts) > 2:
            falhas.append(f"arquivo fora do formato das fontes: fontes/{rel} (só .md, em fontes/ ou fontes/papeis/)")
            continue
        try:
            textos[p] = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            falhas.append(f"fontes/{rel} não está em UTF-8")
    # Os modelos (entregues no brief, não nas páginas) passam pelas mesmas conferências de texto.
    for p in sorted(MODELOS.rglob("*")) if MODELOS.is_dir() else []:
        if not p.is_file() or p.name == ".DS_Store":
            continue
        if p.suffix != ".md" or p.parent != MODELOS:
            falhas.append(f"arquivo fora do formato dos modelos: {p.relative_to(RAIZ)} (só .md, direto em modelos/)")
            continue
        try:
            textos[p] = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            falhas.append(f"{p.relative_to(RAIZ)} não está em UTF-8")
    # O que o motor acrescenta aos agentes e leva ao produto passa pelas mesmas conferências de texto.
    if MOTOR.is_dir():
        for nome in TEXTOS_DO_MOTOR + sorted(f"modelos/{m.name}" for m in (MOTOR / "modelos").glob("*.md")):
            alvo = MOTOR / nome
            if alvo.is_file():
                textos[alvo] = alvo.read_text(encoding="utf-8")
            else:
                falhas.append(f"texto do motor ausente: 03-motor/{nome}")
        montador = MOTOR / "ferramentas" / "montar-agentes.py"
        if montador.is_file():
            textos[montador] = textos_do_montador(montador)
        else:
            falhas.append("texto do motor ausente: 03-motor/ferramentas/montar-agentes.py")
    return textos


def textos_do_montador(arquivo: Path) -> str:
    """As frases que o montador escreve nos agentes (o cabeçalho e o trecho do motor): são regra como as fontes."""
    import ast
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    nos = [n for n in arvore.body if isinstance(n, ast.FunctionDef) and n.name in ("trecho_do_motor", "montar")]
    nos += [n for n in arvore.body if isinstance(n, ast.Assign) and any(getattr(a, "id", "") == "CABECALHO_CORPO" for a in n.targets)]
    frases = [c.value for n in nos for c in ast.walk(n) if isinstance(c, ast.Constant) and isinstance(c.value, str) and " " in c.value.strip()]
    return "\n".join(f.replace("\n", " ") for f in frases)


def nome_de(p: Path) -> str:
    return str(p.relative_to(V7)) if V7 in p.parents else str(p)


def ler_historia() -> dict[Path, str]:
    """A Luz, os arquivos de estado e o plano: não entram nas conferências de número nem de repetição, mas também não
    podem adiar nada nem citar projeto."""
    textos = {p: p.read_text(encoding="utf-8") for p in sorted(V7.glob("0*.md"))}
    plano = RAIZ / "00-plano-camada-2.md"
    if plano.is_file():
        textos[plano] = plano.read_text(encoding="utf-8")
    return textos


def conferir_valores_sem_crase(textos: dict[Path, str], valores: dict[str, tuple[int, str]], falhas: list[str]) -> None:
    for p, t in textos.items():
        if p.name == "valores.md":
            continue
        for nome in valores:
            if re.search(rf"(?<![`\w]){re.escape(nome)}(?![`\w])", t):
                falhas.append(f"`{nome}` citado sem crase em {nome_de(p)} (sem crase o número não aparece ao lado)")


def conferir_nomes_de_valores(textos: dict[Path, str], valores: dict[str, tuple[int, str]], falhas: list[str]) -> None:
    for p, t in textos.items():
        for nome in sorted(set(re.findall(r"`([a-z]+(?:_[a-z]+)+)`", t))):
            if nome not in valores:
                falhas.append(f"`{nome}` em {nome_de(p)} não existe em valores.md")


# Todo programa do Delta-11 que começa sozinho escreve em UTF-8 (08/12/2026). Eles rodam com `python -I`, que ignora o PYTHONUTF8, e no
# Windows a saída iria na página de código dele: um "—" virava um byte que quem lê em UTF-8 não entende (a v7.1.8 parou assim no teste do
# Windows; em 03/12, sete programas tinham recebido a proteção um a um, e dezoito ficaram sem). Não há um lugar só que valha para todos (o
# `-I` também tira a pasta do programa da busca de módulos): cada programa traz a proteção, e este vigia trava o que nascer sem ela.
COMECA_SOZINHO = re.compile(r"^(?:if __name__ == [\"']__main__[\"']|sys\.exit\()", re.MULTILINE)
SAIDA_EM_UTF8 = re.compile(r"reconfigure\(encoding=\"utf-8\"|em_utf8\(sys\.stdout\)")
FORA_DA_CONFERENCIA_DO_ALFABETO = {"bibliotecas-de-terceiros", "__pycache__", "node_modules", "bases"}


def conferir_saida_em_utf8(falhas: list[str]) -> None:
    sem = sorted(nome_de(p) for p in V7.rglob("*.py")
                 if not FORA_DA_CONFERENCIA_DO_ALFABETO & set(p.relative_to(V7).parts)
                 and COMECA_SOZINHO.search(texto := p.read_text(encoding="utf-8", errors="replace")) and not SAIDA_EM_UTF8.search(texto))
    if sem:
        falhas.append("programa(s) que começam sozinhos sem a saída em UTF-8 (no Windows, um acento ou um travessão quebra quem lê; ponha, "
                      "ao começar, `for fluxo in (sys.stdout, sys.stderr): fluxo.reconfigure(encoding=\"utf-8\")`, com `hasattr`): " + ", ".join(sem))


def conferir_programas_compilam(falhas: list[str]) -> None:
    """Todo programa do Delta-11 se lê sem erro de escrita, também o que só roda no Windows: um argumento repetido na prova da junção do
    Windows passou pela gravação no Mac e só quebrou na máquina Windows do GitHub (08/12). Compilar não roda nada."""
    quebrados = []
    for p in sorted(V7.rglob("*.py")):
        if FORA_DA_CONFERENCIA_DO_ALFABETO & set(p.relative_to(V7).parts):
            continue
        try:
            compile(p.read_text(encoding="utf-8", errors="replace"), str(p), "exec")
        except SyntaxError as erro:
            quebrados.append(f"{nome_de(p)}, linha {erro.lineno}: {erro.msg}")
    if quebrados:
        falhas.append("programa(s) com erro de escrita (não abrem em nenhum sistema): " + "; ".join(quebrados))


def pulsos_do_rodador(rodador: Path) -> set[str]:
    """Os nomes dos pulsos que a gravação roda, lidos da lista PULSOS de rodar-pulsos.py sem rodá-lo (cada `Pulso("nome", ...)`)."""
    try:
        arvore = ast.parse(rodador.read_text(encoding="utf-8"))
    except SyntaxError:
        return set()  # o erro de escrita já é dito pela conferência dos programas
    return {no.args[0].value for no in ast.walk(arvore)
            if isinstance(no, ast.Call) and getattr(no.func, "id", "") == "Pulso" and no.args and isinstance(no.args[0], ast.Constant)}


CASO_DA_LEI = re.compile(r"^`([^`]+\.py)` — `([^`]+)`$")


def conferir_pulso_das_leis(falhas: list[str]) -> None:
    """A lei "Pulso": toda lei que roda nomeia, na tabela das leis, o teste e o caso que a provocam; o caso tem de estar no teste,
    e o teste tem de ser um dos que a gravação roda: um pulso da lista de rodar-pulsos.py, que o gancho de commit chama."""
    tabela = FONTES / "leis-do-processo.md"
    gancho = RAIZ / "ferramentas" / "ganchos" / "pre-commit"
    rodador = RAIZ / "ferramentas" / "rodar-pulsos.py"
    if not tabela.is_file() or not gancho.is_file() or not rodador.is_file():
        return  # a falta de um deles já é dita pela conferência dos lugares
    if "rodar-pulsos.py" not in gancho.read_text(encoding="utf-8"):
        falhas.append("o gancho de commit (ganchos/pre-commit) não chama rodar-pulsos.py: nenhum pulso roda na gravação")
        return
    roda_na_gravacao = pulsos_do_rodador(rodador)
    for linha in tabela.read_text(encoding="utf-8").splitlines():
        colunas = [c.strip() for c in linha.strip().strip("|").split("|")]
        if not linha.startswith("| ") or colunas[0] == "Lei" or len(colunas) < 3 or not colunas[2].startswith("roda"):
            continue
        lei = colunas[0]
        achado = CASO_DA_LEI.match(colunas[3]) if len(colunas) > 3 else None
        if not achado:
            falhas.append(f"lei '{lei}' roda sem teste que a provoca: a última coluna de leis-do-processo.md pede `teste.py` — `nome do caso`")
            continue
        teste, caso = achado.groups()
        arquivo = next((pasta / teste for pasta in (RAIZ / "ferramentas", MOTOR / "ferramentas") if (pasta / teste).is_file()), None)
        if arquivo is None and not (RAIZ / "ferramentas" / teste).is_file() and not (MOTOR / "ferramentas").is_dir():
            continue  # um repositório só com as regras, sem o motor: o teste do motor é conferido onde o motor está
        if arquivo is None:
            falhas.append(f"lei '{lei}': o teste {teste} não existe nas ferramentas das regras nem nas do motor")
        elif caso not in arquivo.read_text(encoding="utf-8"):
            falhas.append(f"lei '{lei}': o caso que não está em {teste}: '{caso}'")
        elif Path(teste).stem not in roda_na_gravacao:
            falhas.append(f"lei '{lei}': o teste {teste} não é rodado pela gravação (a lista PULSOS de rodar-pulsos.py)")


def main() -> int:
    falhas: list[str] = []
    conferir_lugares(falhas)
    conferir_saida_em_utf8(falhas)
    conferir_programas_compilam(falhas)
    valores = ler_valores(falhas)
    textos = ler_fontes(falhas)
    conferir_nomes_de_valores(textos, valores, falhas)
    conferir_numeros(textos, valores, falhas)
    conferir_valores_sem_crase(textos, valores, falhas)
    if "frase_repetida_palavras" in valores:
        conferir_repeticoes(textos, valores["frase_repetida_palavras"][0], falhas)
    else:
        falhas.append("valores.md sem `frase_repetida_palavras`")
    conferiu_nomes = conferir_nomes(falhas)
    conferir_caracteres(textos, falhas)
    conferir_proibidas({**textos, **ler_historia()}, falhas)
    conferir_paginas(valores, falhas)
    conferir_pulso_das_leis(falhas)
    if falhas:
        print(f"BLOQUEADO — {len(falhas)} problema(s):")
        for f in falhas:
            print("  -", f)
        return 1
    aviso = "" if conferiu_nomes else " (sem lista de nomes de projeto nesta máquina: nomes NÃO conferidos)"
    regras = sorted([*FONTES.rglob("*.md"), *(RAIZ / "modelos").glob("*.md")])
    print(f"OK — {len(textos)} fontes, {len(list(PAGINAS.glob('*.md')))} páginas, nenhum problema.{aviso} "
          f"Saldo das regras (fontes e modelos): {sum(len(r.read_text(encoding='utf-8').split()) for r in regras)} palavras "
          "(toda correção das regras diz o que apagou, para o texto não só crescer).")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
