#!/usr/bin/env python3
"""Caixa do produto do Delta-11 v7: o jeito de rodar o produto (testes, navegador de teste, servidor, banco, as
ferramentas de linha de comando dos serviços) para todos os agentes e para a esteira.

A caixa de areia do Claude Code não deixa o navegador de teste abrir, nem o banco e as ferramentas em Go conectarem
(provado no ensaio de 2026-10-17). Por isso este programa roda fora dela (chamado com o texto exato da configuração)
e prende o comando com a caixa do próprio Mac: grava só na pasta em que roda, no temporário, nos caches das
ferramentas e, só com `--com-ambiente` (o publicar da esteira; a trava não deixa um agente pedir), no ambiente do dono
que `esteira-comandos.txt` dessa pasta declara (`ambiente: <caminho>`, só dentro de AMBIENTE_DO_DONO: o app em
~/Applications, os dados dele em ~/Library; sem a opção, o `ambiente:` é conferido, mas nada grava nele), e nunca em .git/, .delta-11/, .claude/, no
programa da esteira nem nos arquivos de controle da raiz; não
lê o cofre, o teste guardado, o leitor do teste, as conversas gravadas nem as chaves pessoais do computador. A rede é
livre (o banco e o navegador precisam): por isso o que é segredo fica onde ele não lê.

Uso, sozinho na linha, na pasta em que o agente trabalha (a raiz do produto, ou a da cópia da candidata):
    python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py <comando> [argumentos...]
Para rodar noutra cópia (a de uma candidata, da raiz; a temporária da esteira), o comando roda dentro dela:
    python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py --raiz <cópia> <comando> [argumentos...]
Quem tem o terminal vigiado (Destruidor, Revisor, Selador) põe `olhar` antes de tudo: a pasta fica só para ler (nem
mudar, nem apagar, nem renomear); grava só no que o git ignora (o que a montagem gera, as dependências, os resultados de
teste, o rascunho `.rascunho/`), nunca no `.env`, no temporário e nos caches; do ambiente do dono, só nos dados do app
(não troca o app instalado nem o que liga com o Mac).
Chamada de dentro da própria caixa (a esteira rodando um pulso que chama a caixa), roda direto: a caixa de fora já prende.
A cópia de ataque (o Destruidor ataca a esteira de ponta a ponta): `copia-de-ataque <nome>` monta no temporário, em
`delta11-ataque-<nome>/`, o último commit como um repositório novo, sem o que conta como foi feito (o quadro, o registro,
as lições, os estados, o teste guardado, o leitor, o cofre e os relatos), com uma camada aberta vazia (`quadro/ataque/`).
Numa cópia de ataque, a caixa deixa gravar a cópia inteira (o .git e o .delta-11 dela também), mesmo no modo de olhar:
ela é descartável, e a pasta principal continua proibida; o ambiente do dono (o app instalado, os dados dele, o que liga
com o Mac) fica fechado, e a esteira dali nunca publica (a cópia nasce com `.delta-11/esteira/ensaio`). O relato da
esteira na cópia se lê com `relato-da-copia <nome>` (só o da cópia, nunca o do produto).
A máscara (19/12, no Mac e no Linux): quando o produto tem segredos (o cofre, o .env), o que o comando escreve na tela passa por
aqui, e cada valor deles sai como `[segredo]` (a mesma procura da esteira, segredos.py); sem segredos, o comando escreve direto. No
Windows não há caixa do produto, nem a máscara: lá o produto roda direto no terminal.
"""
from __future__ import annotations

import importlib.util
import json
import re
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DENTRO = "DELTA11_DENTRO_DA_CAIXA_DO_PRODUTO"
# A frase de quando este programa já roda dentro de outra caixa (a de areia do Claude Code): o servidor do Delta-11 recusa com a mesma.
PRESO = ("rodou dentro da caixa de areia do Claude Code, onde ela não abre. Rode sozinha na linha, exatamente "
         "`python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py <comando>` (sem `&&`, `;`, `|`, `cd`, redirecionamento "
         "nem `$(...)`; para encadear, passe `sh -c '<comandos>'` como o comando, sem opção com hífen logo antes do `sh`).")


def sair(motivo: str) -> None:
    print(f"caixa do produto: {motivo}", file=sys.stderr)
    sys.exit(2)


def carregar_sistemas():
    """A gaveta do sistema (sistemas/__init__.py), pelo caminho: ao lado deste programa (na pasta instalada) ou no motor (na fonte)."""
    for pasta in (AQUI / "sistemas", AQUI.parent / "sistemas"):
        if (pasta / "__init__.py").is_file():
            especificacao = importlib.util.spec_from_file_location("sistemas", pasta / "__init__.py")
            modulo = importlib.util.module_from_spec(especificacao)
            especificacao.loader.exec_module(modulo)
            return modulo
    sair("falta a gaveta do sistema (sistemas/) ao lado deste programa: o motor do Delta-11 não está instalado por inteiro "
         "(quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`).")


SISTEMAS = carregar_sistemas()
# A caixa do produto é a do Mac (o sandbox-exec) e, desde 05/12, a do Linux (o bubblewrap); cada gaveta guarda a dela e a conferência
# "já estou preso numa caixa". No Windows não há caixa do produto: a esteira roda o comando no PowerShell, e o terminal é o cercado; daqui,
# no Windows, rodam só os programas do motor (a conferência, o fruto, as peças, o sorteio, a amostra, o relato da cópia: a issue #7), e um
# comando do produto é recusado (sem caixa, ele rodaria solto no computador do dono).
MAC = SISTEMAS.carregar("mac")
LINUX = SISTEMAS.carregar("linux") if SISTEMAS.qual() == "linux" else None


def carregar_o_carimbo():
    """O carimbo.py (ao lado deste programa) diz onde fica a casa do dono (a de mentira, num pulso) e o armazém das bibliotecas."""
    especificacao = importlib.util.spec_from_file_location("carimbo_da_caixa", AQUI / "carimbo.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def armazem_de_bibliotecas() -> Path | None:
    """O armazém único das bibliotecas, na fábrica (`~/.delta-11/armazem-de-bibliotecas`): o único lugar da pasta do Delta-11 que a caixa
    abre. O caminho sai do código do motor (carimbo.py), NUNCA de uma variável de ambiente: quem roda dentro da caixa não escolhe que pasta
    ela abre (senão um comando apontaria o "armazém" para a pasta das chaves). Sem o carimbo.py ao lado, nenhum: a caixa só aperta."""
    if not (AQUI / "carimbo.py").is_file():
        return None
    return Path(os.path.realpath(carregar_o_carimbo().armazem_de_bibliotecas()))


def ambiente_com_o_armazem(ambiente: dict) -> dict:
    """O ambiente do comando com o endereço do armazém para o pnpm (por cima do que vier de fora), e a pasta criada antes de a caixa
    fechar (no Linux, a caixa só liga uma pasta que já existe). Não baixa nada: o armazém enche quando um produto pede a biblioteca."""
    armazem = armazem_de_bibliotecas()
    if armazem is None:
        return ambiente
    try:
        armazem.mkdir(parents=True, exist_ok=True)
    except OSError:
        return ambiente  # sem a pasta, o pnpm segue no lugar padrão dele, que a caixa já deixa gravar
    carimbo = carregar_o_carimbo()  # a memória do pnpm (as fichas das bibliotecas) vai junto, dentro do armazém: é o lugar que a caixa deixa gravar
    return {**ambiente, carimbo.VARIAVEL_DO_ARMAZEM: str(armazem), carimbo.VARIAVEL_DA_MEMORIA_DO_PNPM: str(carimbo.memoria_do_pnpm(armazem))}


def valores_a_mascarar(principal: Path) -> set[str]:
    """Os valores do cofre e do .env do produto (segredos.py, ao lado deste programa); sem o segredos.py, nenhum (a máscara é uma rede a
    mais: a cerca é a caixa não deixar ler o cofre, e a esteira não deixar um segredo entrar nem subir)."""
    arquivo = AQUI / "segredos.py"
    if not arquivo.is_file():
        return set()
    especificacao = importlib.util.spec_from_file_location("segredos_da_caixa", arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    global MASCARAR
    MASCARAR = modulo.mascarar
    return modulo.valores_do_produto(principal)


MASCARAR = None
CORTE = 65536  # sem fim de linha, um pedaço deste tamanho sai assim mesmo (uma barra de progresso, um arquivo sem linhas)


def rodar(comando: list[str], cwd, env: dict, valores: set[str]) -> int:
    """Roda o comando. Com segredos, a saída e os erros dele passam por aqui, linha a linha, com cada valor trocado por `[segredo]`; o que
    ficou sem fim de linha sai depois de 0,2 s parado (uma pergunta na tela). Quando o comando termina, a caixa espera no máximo 2 s pelo
    que ainda está no cano (um programa que ele deixou rodando e segura a saída não prende a caixa)."""
    if not valores or MASCARAR is None:
        return subprocess.run(comando, cwd=cwd, env=env).returncode
    processo = subprocess.Popen(comando, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    destinos = {processo.stdout.fileno(): sys.stdout.buffer, processo.stderr.fileno(): sys.stderr.buffer}
    resto = {fd: b"" for fd in destinos}
    abertos = set(destinos)

    def escrever(fd: int, dados: bytes) -> None:
        if dados:
            try:
                destinos[fd].write(MASCARAR(dados, valores))
                destinos[fd].flush()
            except (BrokenPipeError, OSError):
                pass
    terminou = None
    try:
        while abertos:
            prontos = select.select(list(abertos), [], [], 0.2)[0]
            for fd in prontos:
                pedaco = os.read(fd, CORTE)
                if not pedaco:
                    abertos.discard(fd)
                    escrever(fd, resto[fd])
                    resto[fd] = b""
                    continue
                dados = resto[fd] + pedaco
                corte = max(dados.rfind(b"\n"), dados.rfind(b"\r")) + 1
                if not corte and len(dados) >= CORTE:
                    corte = len(dados)
                escrever(fd, dados[:corte])
                resto[fd] = dados[corte:]
            if not prontos:
                for fd in resto:
                    escrever(fd, resto[fd])
                    resto[fd] = b""
            if processo.poll() is not None:
                terminou = terminou or time.monotonic()
                if time.monotonic() - terminou > 2:
                    break
    except KeyboardInterrupt:
        pass
    for fd in resto:
        escrever(fd, resto[fd])
    return processo.wait()


def automacao_no_github() -> bool:
    """A máquina do teste do GitHub: a esteira, só no modo `--automacao`, põe DELTA11_AUTOMACAO=1, e o GitHub põe GITHUB_ACTIONS=true.
    Precisa das duas. Nenhum agente chega a elas: a trava só deixa passar `sh esteira` sozinho na linha, sem variável na frente."""
    return os.environ.get("DELTA11_AUTOMACAO") == "1" and os.environ.get("GITHUB_ACTIONS") == "true"


def conferir_o_sistema_da_pasta(principal: Path) -> None:
    """A pasta diz em que sistema foi instalada (`sistema:` em .delta-11/motor/VERSAO). Se não é o deste computador (a pasta foi copiada
    de um Mac para um Windows, por exemplo), recusa: falha fechada. Pasta sem o campo (instalada antes dele) não tem o que comparar.
    A única passagem é o teste do GitHub (a automação do repositório), que roda `sh esteira --automacao` numa máquina de cada sistema da
    linha `sistemas:` (05/12), seja qual for o sistema em que o dono instalou: ver `automacao_no_github`."""
    if automacao_no_github():
        return
    try:
        gravado = json.loads((principal / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("sistema")
    except (OSError, ValueError, AttributeError):
        return
    if not isinstance(gravado, str) or not gravado or gravado == SISTEMAS.qual():
        return
    sair(f"esta pasta foi instalada em outro sistema ({gravado}); rode o instalador com --atualizar")


def pasta_principal(raiz_do_programa: Path) -> tuple[Path, Path | None]:
    """A pasta principal do produto e o .git dela (numa cópia de candidata, o .git é o da pasta principal)."""
    comum = subprocess.run(["git", "-C", str(raiz_do_programa), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                           capture_output=True, text=True, encoding="utf-8", env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    if comum.returncode != 0 or not comum.stdout.strip():
        return raiz_do_programa, None
    git = Path(comum.stdout.strip()).resolve()
    return (git.parent if git.name == ".git" else raiz_do_programa), git


def temporarios() -> list[Path]:
    pastas = {Path(tempfile.gettempdir()).resolve(), Path("/private/tmp"), Path("/private/var/folders")}
    return sorted(p for p in pastas if p.exists())


FORA_DA_COPIA_DE_ATAQUE = (".delta-11/quadro", ".delta-11/registro", ".delta-11/licoes.md", ".delta-11/estado", ".delta-11/teste-guardado",
                           ".delta-11/leitor", ".delta-11/cofre", ".delta-11/esteira", ".env", ".env.local")


def e_copia_de_ataque(raiz: Path) -> bool:
    return raiz.name.startswith("delta11-ataque-") and any(t in raiz.parents for t in temporarios())


def copia_de_ataque(principal: Path, nome: str) -> None:
    """Monta a cópia de ataque do último commit e diz onde ela ficou."""
    if not re.fullmatch(r"[a-z0-9-]{1,40}", nome or ""):
        sair("o nome da cópia de ataque é curto, em minúsculas, números e hífen (ex.: destruidor-3).")
    destino = Path(tempfile.gettempdir()).resolve() / f"delta11-ataque-{nome}"
    shutil.rmtree(destino, ignore_errors=True)
    destino.mkdir(parents=True)
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    pacote = subprocess.run(["git", "-C", str(principal), "archive", "--format=tar", "HEAD"], capture_output=True, env=sem_git)
    if pacote.returncode != 0 or subprocess.run(["tar", "-x", "-C", str(destino)], input=pacote.stdout, capture_output=True).returncode != 0:
        sair("não consegui montar a cópia de ataque do último commit.")
    for fora in FORA_DA_COPIA_DE_ATAQUE:
        alvo = destino / fora
        shutil.rmtree(alvo, ignore_errors=True) if alvo.is_dir() else alvo.unlink(missing_ok=True)
    for ambiente in destino.glob(".env.*"):  # 19/12: todo arquivo de ambiente, menos o exemplo (só com os nomes das variáveis)
        if ambiente.name.lower() != ".env.example" and not ambiente.is_dir():
            ambiente.unlink(missing_ok=True)
    camada = destino / ".delta-11" / "quadro" / "ataque"
    (camada / "linhas").mkdir(parents=True)
    (camada / "abertura.md").write_text("# Abertura da cópia de ataque\n", encoding="utf-8")
    (camada / "quadro.md").write_text("# Quadro da cópia de ataque\n\nSituação: aberto\n", encoding="utf-8")
    (destino / ".delta-11" / "esteira").mkdir(parents=True, exist_ok=True)
    (destino / ".delta-11" / "esteira" / "ensaio").write_text("a cópia de ataque nunca envia nem publica\n", encoding="utf-8")
    for passo in (["init", "-q", "-b", "main"], ["config", "user.name", "Ataque do Delta-11"], ["config", "user.email", "ataque@delta-11.invalid"],
                  ["config", "core.hooksPath", "/dev/null"], ["add", "-A"], ["commit", "-q", "-m", "cópia de ataque\n\nDelta-11: instalado"]):
        subprocess.run(["git", "-C", str(destino), *passo], capture_output=True, env=sem_git)
    print(f"cópia de ataque pronta: {destino} (rode nela pela caixa: `python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py olhar --raiz {destino} <comando>`)")


def recorte_do_fruto(raiz: Path, camada: str) -> str:
    """O teste do fruto recortado para uma camada: a linha da tabela daquela camada, os parágrafos que valem para
    toda camada (a lista fechada do que bloqueia o selo incluída) e os parágrafos daquela camada. O texto continua num lugar só, o modelo
    `.delta-11/motor/modelos/testes-do-fruto.md`; o programa só recorta."""
    if not re.fullmatch(r"[1-7]", camada):
        sair("diga a camada (1 a 7): `olhar fruto <camada>`.")
    modelo = raiz / ".delta-11" / "motor" / "modelos" / "testes-do-fruto.md"
    if not modelo.is_file():
        sair("falta o modelo do teste do fruto (.delta-11/motor/modelos/testes-do-fruto.md): rode o instalador com --atualizar.")
    blocos = re.split(r"\n\s*\n", modelo.read_text(encoding="utf-8"))
    saida = []
    for bloco in blocos:
        primeira = bloco.lstrip().splitlines()[0] if bloco.strip() else ""
        if primeira.startswith("# "):
            saida.append(primeira + f" — recorte da Camada {camada}")
        elif primeira.startswith("| Camada"):
            linhas = bloco.strip().splitlines()
            saida.append("\n".join([*linhas[:2], *[l for l in linhas[2:] if l.startswith(f"| {camada}.")]]))
        else:
            titulo = re.match(r"\*\*([^*]+)\*\*", primeira.strip())
            nome = titulo.group(1) if titulo else ""
            camadas_do_titulo = set(re.findall(r"\d", re.sub(r"\bDia 7\b", "", nome))) if re.search(r"Camada", nome) else set()
            if not camadas_do_titulo or camada in camadas_do_titulo:
                saida.append(bloco.strip())
    return "\n\n".join(saida) + "\n"


def relato_da_copia(nome: str) -> None:
    """O último relato da esteira na cópia de ataque `nome` (o Destruidor não lê o .delta-11 de nenhuma outra pasta)."""
    if not re.fullmatch(r"[a-z0-9-]{1,40}", nome or ""):
        sair("diga o nome da cópia de ataque (o mesmo de `copia-de-ataque <nome>`).")
    copia = (Path(tempfile.gettempdir()).resolve() / f"delta11-ataque-{nome}").resolve()
    pasta = copia / ".delta-11" / "esteira"
    if not e_copia_de_ataque(copia) or pasta.is_symlink() or not pasta.is_dir():
        sair(f"não há relato na cópia de ataque {nome}.")
    relatos = sorted((r for r in pasta.glob("*.log") if r.is_file() and not r.is_symlink() and r.resolve().parent == pasta.resolve()),
                     key=lambda r: r.stat().st_mtime)
    if not relatos:
        sair(f"não há relato na cópia de ataque {nome}.")
    print(f"relato {relatos[-1].name}:")
    print(relatos[-1].read_text(encoding="utf-8", errors="replace")[-20000:])


def caches_liberados(principal: Path) -> list[Path]:
    """As pastas de cache das ferramentas (npm, pip...) em que o comando grava: quem diz é o tradutor do programa de agentes
    da instalação (o motor.py da pasta principal, que ninguém altera; nunca o de uma cópia de candidata). Sem o tradutor
    ali, nenhuma: a caixa só aperta."""
    armazem = [a for a in [armazem_de_bibliotecas()] if a is not None]  # o armazém das bibliotecas, pelo caminho fixo do motor
    arquivo = principal / ".claude" / "hooks" / "delta-11" / "motor.py"
    if not arquivo.is_file():
        return armazem
    especificacao = importlib.util.spec_from_file_location("motor_da_pasta_principal", arquivo)
    motor = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(motor)
    return [*[c for c in motor.caches_liberados(principal) if c not in armazem], *armazem]


def perfil(raiz: Path, principal: Path, git: Path | None, olhar: bool, sem_ambiente: bool = False, *,
           arquivos_privados: tuple[str, ...] = ()) -> str:
    """O perfil da caixa do Mac (o `sandbox-exec`), montado pela gaveta do Mac com o que não é do Mac: o mapa da trava, os caches
    das ferramentas, os temporários e se a pasta é uma cópia de ataque."""
    mapa = json.loads((principal / ".claude" / "hooks" / "delta-11" / "lugares.json").read_text(encoding="utf-8"))
    caches = caches_liberados(principal)
    try:
        return MAC.perfil_do_sandbox_exec(raiz, principal, git, olhar, sem_ambiente, mapa=mapa, caches=caches, temporarios=temporarios(),
                                          ataque=e_copia_de_ataque(raiz), arquivos_privados=arquivos_privados)
    except MAC.Recusa as recusa:
        sair(str(recusa))


class SinalDeVida:
    """Enquanto um comando do produto roda pela caixa (a bateria de testes leva meia hora com a máquina cheia), deixa o mesmo sinal que a
    esteira deixa em `.delta-11/esteira/rodando/`: o CRONOS que espera esse comando não conta como caído, e o quadro não conta como trabalho
    parado (12/12: durante um comando longo nada se escreve, e o vigia dizia "nenhum coordenador vivo" com o CRONOS trabalhando)."""

    def __init__(self, principal: Path):
        self.sinal = None
        if os.environ.get("DELTA11_PELA_ESTEIRA"):
            return  # chamada pela esteira, que já deixa o sinal dela
        try:
            quadros = principal / ".delta-11" / "quadro"
            abertos = []
            for pasta in sorted(p for p in quadros.iterdir() if p.is_dir()) if quadros.is_dir() else []:
                # o mesmo critério do vigia (`quadro_aberto` de registro_de_cronos.py): só é quadro a pasta com `abertura.md` ou um `quadro.md` com texto
                # (a pasta `camada-N` vazia que o instalador cria não é), e aberto é o que a Situação não diz selado, encerrado, feito nem parada
                texto = (pasta / "quadro.md").read_text(encoding="utf-8", errors="replace") if (pasta / "quadro.md").is_file() else ""
                if not (pasta / "abertura.md").is_file() and not texto:
                    continue
                achado = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto, re.IGNORECASE)
                valor = achado.group(1).strip().strip("*_ ").lower() if achado else ""
                if not (valor.startswith(("selad", "encerrad", "feit")) or re.match(r"parada\b", valor)):
                    abertos.append(pasta.name)
            comeco = SISTEMAS.gaveta().inicio_do_processo(os.getpid())
            if abertos and comeco:
                pasta = principal / ".delta-11" / "esteira" / "rodando"
                pasta.mkdir(parents=True, exist_ok=True)
                self.sinal = pasta / f"caixa-{os.getpid()}"
                self.sinal.write_text(" ".join(abertos) + "\n" + comeco + "\n", encoding="utf-8")
        except (OSError, AttributeError):
            self.sinal = None  # sem o sinal, o comando roda igual: ele só evita um alarme falso

    def __enter__(self):
        return self

    def __exit__(self, *erro):
        if self.sinal:
            self.sinal.unlink(missing_ok=True)


def main() -> None:
    args = sys.argv[1:]
    olhar = args[:1] == ["olhar"]
    args = args[1:] if olhar else args
    raiz_pedida, sem_ambiente = None, True
    while args[:1] in (["--raiz"], ["--com-ambiente"]):
        if args[0] == "--com-ambiente":  # só o publicar da esteira: grava no ambiente do dono (a trava não deixa um agente pedir)
            sem_ambiente, args = False, args[1:]
            continue
        if len(args) < 2:
            sair("falta a pasta depois de --raiz.")
        raiz_pedida, args = Path(args[1]).resolve(), args[2:]
    if not args:
        sair("falta o comando. Uso: python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py <comando> [argumentos...]")
    preso = (LINUX or MAC).preso_em_outra_caixa()
    if os.environ.get(DENTRO) == "1" and preso:
        if raiz_pedida:
            os.chdir(raiz_pedida)
        SISTEMAS.gaveta().substituir_processo(args)  # já dentro da caixa (a marca e a prova de estar preso): ela continua prendendo este comando
    raiz_do_programa = AQUI.parent.parent.parent
    principal, git = pasta_principal(raiz_do_programa)
    conferir_o_sistema_da_pasta(principal)
    copias = principal / ".claude" / "worktrees"
    if raiz_do_programa != principal and raiz_do_programa.parent != copias:
        sair("esta caixa não está na pasta do produto nem numa cópia de candidata dele.")
    raiz = raiz_do_programa
    if args[:1] == ["copia-de-ataque"]:
        copia_de_ataque(principal, args[1] if len(args) > 1 else "")
        return
    if args[:1] == ["conferencia"]:  # a conferência por programa da camada (só lê): o Selador não refaz à mão o que ela verifica
        especificacao = importlib.util.spec_from_file_location("conferencia_do_delta11", AQUI / "conferencia.py")
        conferencia = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(conferencia)
        sys.exit(conferencia.main(args[1:], principal))
    if args[:1] == ["fruto"]:  # o recorte do teste do fruto de uma camada (só lê): o Selador e o Destruidor carregam só o que julgam
        print(recorte_do_fruto(principal, args[1] if len(args) > 1 else ""), end="")
        return
    if args[:1] == ["pecas"]:  # a preparação das peças prontas (o CRONOS): confere na loja, busca o manual e grava só em .delta-11/pecas/
        especificacao = importlib.util.spec_from_file_location("pecas_do_delta11", AQUI / "pecas.py")
        pecas = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(pecas)
        sys.exit(pecas.main(args[1:], principal))
    if args[:1] == ["sorteio"]:  # o sorteio de cada direção da Camada 1 (o ATLAS): grava só em .delta-11/luz/amostras/sorteio.md
        especificacao = importlib.util.spec_from_file_location("sorteio_do_delta11", AQUI / "sorteio.py")
        sorteio = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(sorteio)
        sys.exit(sorteio.main(args[1:], principal))
    if args[:1] == ["amostra"]:  # a cópia byte a byte para a pasta de uma direção da Camada 1 (o PIXEL e o ATLAS): grava só em .delta-11/luz/amostras/<direção>/
        especificacao = importlib.util.spec_from_file_location("amostra_do_delta11", AQUI / "amostra.py")
        amostra = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(amostra)
        sys.exit(amostra.main(args[1:], principal))
    if args[:1] == ["relato-da-copia"]:
        relato_da_copia(args[1] if len(args) > 1 else "")
        return
    if args[:1] == ["apagar-copia-de-ataque"]:
        nome = args[1] if len(args) > 1 else ""
        if not re.fullmatch(r"[a-z0-9-]{1,40}", nome):
            sair("diga o nome da cópia de ataque (o mesmo de `copia-de-ataque <nome>`).")
        copia = Path(tempfile.gettempdir()).resolve() / f"delta11-ataque-{nome}"
        if e_copia_de_ataque(copia) and not copia.is_symlink():
            shutil.rmtree(copia, ignore_errors=True)
        print(f"cópia de ataque {nome} apagada.")
        return
    if SISTEMAS.qual() == "windows" and not automacao_no_github():
        sair("no Windows a caixa do produto roda só os programas do motor (conferencia, fruto, pecas, sorteio, amostra, relato-da-copia): "
             "o produto (testes, servidor, montagem) roda direto no terminal, que já é o cercado.")
    if raiz_pedida:
        no_temporario = any(t in raiz_pedida.parents for t in temporarios())
        if not (no_temporario or (raiz_pedida.parent == copias and raiz_pedida.is_dir())):
            sair(f"--raiz só aceita a cópia de uma candidata (`.claude/worktrees/<cópia>`) ou uma cópia no temporário (a da esteira); recebeu {raiz_pedida}.")
        raiz = raiz_pedida
    if LINUX is not None and not automacao_no_github():
        if preso:
            sair(PRESO)
        motivo = LINUX.motivo_sem_caixa()
        if motivo:
            sair(f"sem a caixa do Linux, nada roda ({motivo}).")
        try:
            declara_ambiente = bool(MAC.ambiente_do_dono(raiz, olhar, criar=False))
        except MAC.Recusa:
            declara_ambiente = True
        if declara_ambiente:
            sair("`ambiente:` é do app de Mac: no Linux, o produto grava só na pasta dele (e o publicar, pelo que a montagem gera).")
        mapa = json.loads((principal / ".claude" / "hooks" / "delta-11" / "lugares.json").read_text(encoding="utf-8"))
        ambiente_do_comando = ambiente_com_o_armazem({**os.environ, DENTRO: "1"})  # cria a pasta do armazém antes de montar a caixa
        caixa = LINUX.comando_da_caixa(raiz, principal, git, olhar, [], mapa=mapa, caches=caches_liberados(principal), temporarios=temporarios(),
                                       ataque=e_copia_de_ataque(raiz))
        valores = valores_a_mascarar(principal)
        with SinalDeVida(principal):
            codigo = rodar([*caixa, *args], raiz if raiz_pedida else os.getcwd(), ambiente_do_comando, valores)
        sys.exit(codigo)
    if not MAC.tem_sandbox_exec():
        # A máquina do teste do GitHub (a automação do repositório): descartável, não guarda cofre nem conversas.
        print("caixa do produto: sem sandbox-exec nesta máquina; rodando sem a caixa (só vale fora do computador do dono).", file=sys.stderr)
        os.chdir(raiz)
        SISTEMAS.gaveta().substituir_processo(args)
    if preso:
        sair(PRESO)
    ambiente_do_comando = ambiente_com_o_armazem({**os.environ, DENTRO: "1"})
    regras_da_caixa = perfil(raiz, principal, git, olhar, sem_ambiente)
    valores = valores_a_mascarar(principal)
    with tempfile.NamedTemporaryFile("w", suffix=".sb", prefix="caixa-do-produto-", delete=False, encoding="utf-8") as arquivo:
        arquivo.write(regras_da_caixa)
    try:
        with SinalDeVida(principal):
            codigo = rodar(["sandbox-exec", "-f", arquivo.name, *args], raiz if raiz_pedida else os.getcwd(), ambiente_do_comando, valores)
        sys.exit(codigo)
    finally:
        os.remove(arquivo.name)


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    main()
