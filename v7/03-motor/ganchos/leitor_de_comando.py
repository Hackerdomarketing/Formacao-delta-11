"""Leitor de comando do terminal do Delta-11 v7 (26/12): lê um comando do bash ou do zsh como o terminal lê, letra por letra, só com a biblioteca padrão.

Devolve os comandos simples, cada um como a lista das palavras que o programa recebe (sem as aspas), também os de dentro de `$(...)`, das crases,
de `<(...)` e `>(...)`, dos parênteses e do heredoc sem aspas no marcador. O que só se sabe na hora de rodar vira `\\0`: a resposta de outro comando,
a conta, a variável fora de aspas (o bash a parte em várias palavras) e as chaves fora de aspas (`{src,..}` vira duas pastas). A variável entre
aspas duplas fica escrita (`$PWD`): é uma palavra só. O que o leitor não entende levanta `NaoLi`, e quem chama decide (na trava: na dúvida, barra).
"""
from __future__ import annotations

import re


class NaoLi(Exception):
    """O comando tem uma forma que o leitor não sabe ler com certeza."""


# As palavras do próprio terminal que abrem ou fecham um bloco: no começo de um comando, não são o programa.
PALAVRAS_DO_TERMINAL = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "{", "}", "!"}
SEPARA = " \t\n;&|<>()"
FUNDO_MAXIMO = 30  # respostas e parênteses um dentro do outro; o que passa disso não se lê
DESVIO = re.compile(r"<<<|<<-|<<|<>|<&|>>|>&|>\||&>>|&>|<|>")
CRASE = re.compile(r"`((?:\\.|[^`\\])*)`", re.DOTALL)
DA_CONTA = re.compile(r"[\w\s$+\-*/%<>=!&|^~?:,]")  # o que pode ir numa conta `$(( ... ))`, além dos parênteses
VARIAVEL_COM_CHAVES = re.compile(r"\$\{[^{}$`'\"\\()]*\}")
# Entre aspas, só `"${NOME}"` e `"$NOME"` ficam como estão escritos: a trava sabe trocar o `$PWD` e barra quando o comando dá valor ao nome
# (`X=-f...; git grep "$X"`). O `$_` é a última palavra do comando anterior: vale como as especiais, que só se sabem na hora.
NOME_COM_CHAVES = re.compile(r"\$\{(?:[A-Za-z]\w*|_\w+)\}")
NOME = re.compile(r"\$(?:[A-Za-z]\w*|_\w+)")
VARIAVEL = re.compile(r"\$(?:[A-Za-z_]\w*|[0-9@*#?$!=~^+-])")
ASPAS_DO_DOLAR = re.compile(r"\$'((?:\\.|[^'\\])*)'", re.DOTALL)
CHAVES_QUE_ABREM = re.compile(r"\{[^{}]*(?:,|\.\.)[^{}]*\}")  # `{a,b}` e `{1..3}`: o terminal troca por várias palavras


class Comando(list):
    """As palavras de um comando simples, e de onde ele veio."""
    antes = ""  # o que veio antes dele: "", ";", "&&", "||", "|", "&" ou "\n"
    fundo = 0  # quantos parênteses ou respostas estão por fora
    entrada = False  # recebe texto pela entrada (`<`, `<<`, `<<<`)

    def sem_a_primeira(self) -> "Comando":
        """O mesmo comando sem a primeira palavra, e com o mesmo de onde veio (`X=1 git grep`: a atribuição não é o programa)."""
        resto = Comando(self[1:])
        resto.antes, resto.fundo, resto.entrada = self.antes, self.fundo, self.entrada
        return resto


def ler(texto: str, fundo: int = 0, saida: list | None = None) -> list:
    """Os comandos simples do texto, na ordem em que o leitor os encontra (os de dentro de uma resposta vêm antes do comando que a usa)."""
    saida = [] if saida is None else saida
    if fundo > FUNDO_MAXIMO:
        raise NaoLi("aninhado demais")
    fim = _lista(texto, 0, "", fundo, saida)
    if fim < len(texto):
        raise NaoLi("sobrou texto")
    return saida


def _lista(t: str, i: int, fecha: str, fundo: int, saida: list) -> int:
    """Lê comandos até o fim do texto ou até o parêntese que fecha (`fecha`). Devolve onde parou."""
    atual, pendentes, op = Comando(), [], ""

    def encerra(novo_op: str) -> None:
        nonlocal atual, op
        if atual:
            atual.antes, atual.fundo = op, fundo
            saida.append(atual)
            op = novo_op
        elif novo_op != "\n":
            op = novo_op
        atual = Comando()

    n = len(t)
    while i < n:
        c = t[i]
        if c in " \t":
            i += 1
        elif t.startswith("\\\n", i):
            i += 2
        elif c == "#":  # o comentário só começa no começo de uma palavra
            j = t.find("\n", i)
            i = n if j < 0 else j
        elif c == "\n":
            encerra("\n")
            i += 1
            for marcador, tira_tab, cru in pendentes:
                corpo = []
                while i < n:
                    j = t.find("\n", i)
                    j = n if j < 0 else j
                    linha, i = t[i:j], j + 1
                    if (linha.lstrip("\t") if tira_tab else linha) == marcador:
                        break
                    corpo.append(linha)
                if not cru:  # sem aspas no marcador, o terminal roda o que está em `$(...)` e nas crases
                    _so_respostas("\n".join(corpo), fundo, saida)
            pendentes = []
        elif c in ";&|" and not t.startswith("&>", i):
            par = t[i:i + 2]
            novo = par if par in ("&&", "||") else "|" if par == "|&" else c
            encerra(novo)
            i += 2 if par in ("&&", "||", "|&", ";;") else 1
        elif c == ")":
            if fecha != ")":
                raise NaoLi("parêntese sobrando")
            encerra(";")
            return i + 1
        elif c == "(":
            if atual:
                raise NaoLi("parêntese no meio do comando (função, lista ou curinga do zsh)")
            i = _lista(t, i + 1, ")", fundo + 1, saida)
        elif c in "<>" and t.startswith("(", i + 1):
            i = _lista(t, i + 2, ")", fundo + 1, saida)
            atual.append("\0")
        elif c in "<>&":
            m = DESVIO.match(t, i)
            sinal, i = m[0], m.end()
            while i < n and t[i] in " \t":
                i += 1
            alvo, i, com_aspas = _palavra(t, i, fundo, saida)
            if alvo is None:
                raise NaoLi("desvio sem destino")
            if sinal.startswith("<"):
                atual.entrada = True
            if sinal in ("<<", "<<-"):
                pendentes.append((alvo, sinal == "<<-", com_aspas))
        else:
            palavra, j, _ = _palavra(t, i, fundo, saida)
            if palavra is None or j == i:
                raise NaoLi("não andei")
            i = j
            if palavra.isdigit() and i < n and t[i] in "<>":  # o 2 de `2>/dev/null`
                continue
            if not atual and palavra in ("case", "function"):  # a função (`function f { ...; }; f`) roda o corpo mais tarde, onde for chamada
                raise NaoLi(palavra)
            if atual or palavra not in PALAVRAS_DO_TERMINAL:
                atual.append(palavra)
    if fecha:
        raise NaoLi("faltou fechar parêntese")
    encerra("")
    return i


def _palavra(t: str, i: int, fundo: int, saida: list) -> tuple[str | None, int, bool]:
    """Uma palavra a partir de `i`: o texto dela sem as aspas, onde ela acaba e se teve aspas (o marcador do heredoc com aspas não roda nada)."""
    pedacos, sem_aspas, com_aspas, comecou, n = [], [], False, False, len(t)
    while i < n:
        c = t[i]
        if c in SEPARA:
            break
        comecou = True
        if c == "\\":
            if t[i + 1:i + 2] != "\n":
                pedacos.append(t[i + 1:i + 2])
                com_aspas = True
            i += 2
        elif c == "'":
            j = t.find("'", i + 1)
            if j < 0:
                raise NaoLi("aspa simples aberta")
            pedacos.append(t[i + 1:j])
            i, com_aspas = j + 1, True
        elif c == '"' or t.startswith('$"', i):  # `$"grep"`: o bash lê `grep` (a tradução do texto), o zsh lê `$grep`; o leitor não sabe qual
            if c == "$":
                pedacos.append("\0")
                i += 1
            i, com_aspas = _aspas_duplas(t, i + 1, fundo, saida, pedacos), True
        elif t.startswith("$'", i):
            m = ASPAS_DO_DOLAR.match(t, i)
            if not m:
                raise NaoLi("$' aberto")
            pedacos.append("\0" if "\\" in m[1] else m[1])
            i, com_aspas = m.end(), True
        elif c in "$`":
            i = _troca(t, i, fundo, saida, pedacos, False)
        else:
            if c == "~" and (not pedacos or (sem_aspas and pedacos[-1] == sem_aspas[-1] in "=:")) or c == "=" and not pedacos:
                pedacos.append("\0")  # `~`, `~/x`, `X=~/x`: o terminal troca pela pasta da casa; `=w`: o zsh troca pelo caminho do programa
            pedacos.append(c)
            sem_aspas.append(c)
            i += 1
    if t.startswith("(", i) and comecou:
        raise NaoLi("parêntese colado na palavra")
    if CHAVES_QUE_ABREM.search("".join(sem_aspas)):
        pedacos.append("\0")
    return ("".join(pedacos) if comecou else None), i, com_aspas


def _aspas_duplas(t: str, i: int, fundo: int, saida: list, pedacos: list) -> int:
    """Lê de dentro de aspas duplas até a que fecha. Devolve o lugar depois dela."""
    n = len(t)
    while i < n:
        c = t[i]
        if c == '"':
            return i + 1
        if c == "\\" and t[i + 1:i + 2] in ('"', "\\", "$", "`", "\n"):
            pedacos.append("" if t[i + 1] == "\n" else t[i + 1])
            i += 2
        elif c in "$`":
            i = _troca(t, i, fundo, saida, pedacos, True)
        else:
            pedacos.append(c)
            i += 1
    raise NaoLi("aspa dupla aberta")


def _troca(t: str, i: int, fundo: int, saida: list, pedacos: list, entre_aspas: bool) -> int:
    """O que começa com `$` ou com crase. Os comandos de dentro vão para `saida`; no lugar fica `\\0`."""
    if t[i] == "`":
        m = CRASE.match(t, i)
        if not m:
            raise NaoLi("crase aberta")
        ler(re.sub(r"\\([`\\$])", r"\1", m[1]), fundo + 1, saida)
        pedacos.append("\0")
        return m.end()
    if t.startswith("$((", i):
        pedacos.append("\0")
        return _fim_da_conta(t, i + 3)
    if t.startswith("$(", i):
        j = _lista(t, i + 2, ")", fundo + 1, saida)
        pedacos.append("\0")
        return j
    if t.startswith("${", i):
        m = VARIAVEL_COM_CHAVES.match(t, i)
        if not m:
            raise NaoLi("${...} com coisa dentro")
        pedacos.append(m[0] if entre_aspas and NOME_COM_CHAVES.fullmatch(m[0]) else "\0")  # `"${a[@]}"` vira várias palavras
        return m.end()
    m = VARIAVEL.match(t, i)
    if m and (not entre_aspas or not NOME.fullmatch(m[0])):  # fora de aspas, o bash parte o valor em palavras e troca os curingas; `"$@"`
        pedacos.append("\0")                                # vira várias palavras, e `"$1"` vem de quem chamou
        return m.end()
    pedacos.append("$")
    return i + 1


def _fim_da_conta(t: str, i: int) -> int:
    """Onde termina a conta que começa em `i` (logo depois de `$((`): os parênteses de dentro, como em `$(( (1+2)*3 ))`, contam aos pares. Uma
    resposta de comando dentro da conta (`$(( $(cat x) ))`) não se lê."""
    abertos = 0
    while i < len(t):
        if t.startswith("$(", i):
            raise NaoLi("resposta de comando dentro de uma conta")
        if t[i] == "(":
            abertos += 1
        elif t[i] == ")":
            if not abertos:
                if t.startswith("))", i):
                    return i + 2
                raise NaoLi("conta que não fecha com `))`")
            abertos -= 1
        elif not DA_CONTA.match(t[i]):
            raise NaoLi("conta que não sei ler")
        i += 1
    raise NaoLi("conta aberta")


def _so_respostas(corpo: str, fundo: int, saida: list) -> None:
    """No corpo de um heredoc sem aspas no marcador, só o que está em `$(...)` e nas crases roda."""
    i = 0
    while i < len(corpo):
        if corpo[i] == "\\":
            i += 2
        elif corpo.startswith("$(", i) or corpo[i] == "`":
            i = _troca(corpo, i, fundo, saida, [], True)
        else:
            i += 1
