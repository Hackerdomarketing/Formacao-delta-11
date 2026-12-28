#!/usr/bin/env python3
"""Código real dá zero recusa (28/12, v7.1.23, seção 4 do plano do alarme falso de senha).

A procura de segredos (`segredos.achar`) barra só o que tem certeza: o formato de um fornecedor, o valor do cofre, o bloco de chave privada.
Este teste passa por ela dois montes de código comum e exige ZERO recusa:

1. linhas comuns de TypeScript, JavaScript, React, Python, YAML, TOML, JSON e SQL, com nomes como token, chave, senha, key e secret usados
   como código normal (inclusive as formas do alarme falso de 28/12, generalizadas, sem nome de projeto);
2. o conjunto fixo guardado em `codigo-real-sem-segredo/` (seção 7, item 8): código de licença livre copiado sem mudança (origem e
   licença em ORIGEM-E-LICENCA.txt) e as linhas de produto que deram alarme falso, já generalizadas. Não lê a biblioteca do Python da
   máquina: o resultado é o mesmo em qualquer computador, e tem de levar menos de 1 minuto.

E passa as linhas dos dois ataques de 28/12 (`codigo-real-sem-segredo/linhas-dos-ataques.txt`), cada uma com o que se espera: `barra`
(a procura acha), `avisa` (só `possiveis_segredos` acha: a regra genérica ou, desde a seção 10 do plano, a senha dentro de um
endereço) ou `passa`. Os valores falsos são montados na hora, nunca gravados: entre eles os
prefixos novos no formato inteiro, `pypi-AgE...` e `<14>.atlasv1.<60+>`, e um parecido de cada que não acusa.

A senha dentro de um endereço também só avisa (seção 10): a linha 34 de `de-fora/httpx-0.28.1/_urls.py`, documentação com e-mail e
senha de exemplo, fica no conjunto e tem de dar zero recusa, como todo o resto.

O que `segredos.possiveis_segredos` acha é só aviso: o teste conta e mostra arquivo, linha e tipo, nunca o valor.
No fim diz quanto tempo levou.
"""
from __future__ import annotations

import importlib.util
import secrets as gerador
import string
import sys
import time
from pathlib import Path

MOTOR = Path(__file__).resolve().parents[1]
SEGREDOS = MOTOR / "ganchos" / "segredos.py"
CONJUNTO_FIXO = Path(__file__).resolve().parent / "codigo-real-sem-segredo"
EXTENSOES_LIDAS = (".py", ".js", ".ts", ".jsx", ".tsx")
LIMITE_DE_TEMPO = 60.0
AVISOS_MOSTRADOS = 15


def carregar_segredos():
    especificacao = importlib.util.spec_from_file_location("segredos_do_codigo_real", str(SEGREDOS))
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


# Linhas comuns, por linguagem. Nenhuma tem segredo: são o jeito normal de escrever código que lida com token, chave, senha e segredo.
LINHAS_COMUNS = {
    "comum.ts": [
        "const token = sessao?.access_token ?? null;",
        "const focoNaChave = foco?.closest('.campo-da-chave');",
        "const usuario = resposta!.dados.usuario;",
        "const chave: string | null = null;",
        "chave: \"teste-chave-1\" as string | null,",
        "const CHAVE = \"teste-chave-1\";",
        "const senha = formulario.get(\"senha\") as string;",
        "const secret = process.env.STRIPE_SECRET_KEY;",
        "const apiKey = import.meta.env.VITE_API_KEY;",
        "export const TOKEN_KEY = \"auth.token\";",
        "const tokenType: TokenType = \"bearer\";",
        "const chaves = Object.keys(registro).filter((chave) => chave.startsWith(\"item_\"));",
        "const senhaValida = senha.length >= 8 && /[0-9]/.test(senha);",
        "const resultado = await cliente.rpc(\"criar_convite\", { p_chave: \"teste-chave-2\" });",
        "type Credenciais = { email: string; senha: string; token?: string };",
        "const secretRef = useRef<HTMLInputElement>(null);",
        "const header = `Bearer ${token}`;",
        "const password = Deno.env.get(\"SMTP_PASSWORD\")!;",
        "const segredo = obterSegredo(\"pagamentos\");",
        "if (token === undefined) throw new Error(\"sem token\");",
        "const chaveDoCache = `lista:${pagina}:${filtro}`;",
        "const apiKeyHeader = \"x-api-key\";",
        "const authToken = localStorage.getItem(\"authToken\");",
        "export const placeholderDaSenha = \"Digite sua senha\";",
        "const secretKey = config.chaves.secreta;",
        "const accessToken = (await supabase.auth.getSession()).data.session?.access_token;",
        "const token_type = data[\"token_type\"];",
        "const key = `${prefixo}::${id}`;",
    ],
    "comum.jsx": [
        "<input type=\"password\" name=\"senha\" placeholder=\"Sua senha\" />",
        "<label htmlFor=\"token\">Código de acesso</label>",
        "const [senha, setSenha] = useState(\"\");",
        "const [token, setToken] = useState(null);",
        "{lista.map((item) => <Linha key={item.id} chave={item.chave} />)}",
        "<CampoDeSenha value={senha} onChange={(evento) => setSenha(evento.target.value)} />",
        "const secret = props.secret ?? \"\";",
        "fetch(url, { headers: { Authorization: `Bearer ${token}` } });",
        "const chaveDaLista = useMemo(() => itens.map((i) => i.id).join(\"-\"), [itens]);",
        "export default function TelaDeSenha({ token }) { return <Formulario token={token} />; }",
    ],
    "comum.js": [
        "module.exports = { secret: process.env.SESSION_SECRET };",
        "const token = req.headers.authorization?.split(\" \")[1];",
        "const chave = crypto.randomUUID();",
        "const senhaHash = await bcrypt.hash(senha, 12);",
        "exports.apiKey = process.env.API_KEY || \"\";",
        "const tokens = new Map();",
        "app.post(\"/token\", criarToken);",
        "const { password, ...resto } = usuario;",
    ],
    "comum.py": [
        "token = os.environ[\"GITHUB_TOKEN\"]",
        "SECRET_KEY = os.environ.get(\"SECRET_KEY\", \"\")",
        "senha = getpass.getpass(\"Senha: \")",
        "chave = hashlib.sha256(conteudo).hexdigest()",
        "api_key = config[\"api\"][\"key\"]",
        "password = input(\"password: \")",
        "token_type = \"bearer\"",
        "secret = secrets.token_hex(32)",
        "chave_de_teste = \"teste-chave-3\"",
        "def validar_token(token: str) -> bool:",
        "if not senha or len(senha) < 8:",
        "self.chave = chave or gerar_chave()",
        "TOKEN_URL = \"https://example.com/oauth/token\"",
        "headers = {\"Authorization\": f\"Bearer {token}\"}",
        "chaves = sorted(registro.keys())",
        "password_field = forms.CharField(widget=forms.PasswordInput)",
    ],
    "comum.yml": [
        "token: ${{ secrets.GITHUB_TOKEN }}",
        "api_key: ${API_KEY}",
        "password: \"{{ senha_do_banco }}\"",
        "secret_name: segredo-do-banco",
        "key: cache-${{ hashFiles('**/package-lock.json') }}",
        "senha: changeme",
        "token: dummy_token_123456",
    ],
    "comum.toml": [
        "token = \"${TOKEN}\"",
        "api_key_env = \"API_KEY\"",
        "secret = \"placeholder\"",
        "senha = \"exemplo\"",
        "key = \"chave-de-exemplo\"",
    ],
    "comum.json": [
        "\"token\": \"\",",
        "\"apiKey\": \"YOUR_API_KEY\",",
        "\"password\": \"<senha>\",",
        "\"secret\": \"${SECRET}\",",
        "\"chave\": \"teste-chave-4\",",
        "\"tokenType\": \"bearer\",",
    ],
    "comum.sql": [
        "create table chaves (id uuid primary key, chave text not null unique);",
        "alter table usuarios add column senha_hash text;",
        "select token from sessoes where usuario_id = auth.uid();",
        "insert into convites (chave) values ('teste-chave-5');",
        "create policy \"so o dono le o token\" on sessoes for select using (auth.uid() = usuario_id);",
        "update usuarios set senha_hash = crypt(p_senha, gen_salt('bf')) where id = p_id;",
    ],
}


def ao_acaso(n: int, letras: str = string.ascii_letters + string.digits) -> str:
    return "".join(gerador.choice(letras) for _ in range(n))


def marcas() -> dict[str, str]:
    """Os valores falsos das linhas dos ataques, montados agora (nunca gravados)."""
    base64_de_endereco = string.ascii_letters + string.digits + "_-"
    comeco_do_pypi = "pypi-" + "AgEIcHlwaS5vcmc"
    return {
        "PYPI": comeco_do_pypi + ao_acaso(70, base64_de_endereco),
        "PYPI_CURTO": comeco_do_pypi + ao_acaso(10),
        "ATLAS": ao_acaso(14, string.ascii_lowercase + string.digits) + ".atlas" + "v1." + ao_acaso(64, base64_de_endereco),
        "ATLAS_CURTO": ao_acaso(14, string.ascii_lowercase + string.digits) + ".atlas" + "v1." + ao_acaso(20),
        "GITHUB": "gh" + "p_" + ao_acaso(36),
        "AWS_DE_EXEMPLO": "wJalrXUtnFEMI/K7MDENG/bPxRfiCY" + "EXAMPLE" + "KEY",
    }


def preencher(linha: str, valores: dict[str, str]) -> str:
    for nome, valor in valores.items():
        linha = linha.replace("{%s}" % nome, valor)
    while "{ALEATORIO:" in linha:
        comeco = linha.index("{ALEATORIO:"); fim = linha.index("}", comeco)
        linha = linha[:comeco] + ao_acaso(int(linha[comeco + 11:fim])) + linha[fim + 1:]
    while "{HEX:" in linha:
        comeco = linha.index("{HEX:"); fim = linha.index("}", comeco)
        linha = linha[:comeco] + ao_acaso(int(linha[comeco + 5:fim]), "0123456789abcdef") + linha[fim + 1:]
    return linha


def linhas_com_tab(arquivo: Path) -> list[tuple[str, str]]:
    return [tuple(l.split("\t", 1)) for l in arquivo.read_text(encoding="utf-8").splitlines() if "\t" in l]


def arquivos_de_fora() -> list[Path]:
    return sorted(a for a in (CONJUNTO_FIXO / "de-fora").rglob("*") if a.is_file() and a.suffix in EXTENSOES_LIDAS)


def main() -> int:
    inicio = time.monotonic()
    segredos = carregar_segredos()
    possiveis = getattr(segredos, "possiveis_segredos", None)
    falhas: list[str] = []
    recusas: list[str] = []  # arquivo:linha: tipo, nunca o valor
    avisos: list[str] = []

    montes: list[tuple[str, str]] = [(nome, "\n".join(linhas) + "\n") for nome, linhas in LINHAS_COMUNS.items()]
    arquivos = arquivos_de_fora()
    for arquivo in arquivos:
        montes.append((arquivo.relative_to(CONJUNTO_FIXO).as_posix(), arquivo.read_text(encoding="utf-8")))
    do_produto = linhas_com_tab(CONJUNTO_FIXO / "linhas-do-produto.txt")
    montes.append(("linhas-do-produto.txt", "\n".join(linha for _, linha in do_produto) + "\n"))

    for nome, texto in montes:
        for linha, tipo in segredos.achar(texto):
            recusas.append("%s:%d: %s" % (nome, linha, tipo))
        if possiveis is not None:
            for linha, tipo in possiveis(texto):
                avisos.append("%s:%d: %s" % (nome, linha, tipo))

    if recusas:
        falhas.append("%d recusa(s) em código comum (devia ser zero)" % len(recusas))
    if any(r.startswith("de-fora/httpx-0.28.1/_urls.py:34:") for r in recusas):
        falhas.append("a linha 34 do httpx _urls.py (documentação com senha de exemplo num endereço) foi recusada: ela só pode avisar")
    if possiveis is None:
        falhas.append("falta a função `possiveis_segredos(texto) -> list[tuple[int, str]]` em segredos.py")
    if not arquivos or not do_produto:
        falhas.append("o conjunto fixo está vazio em %s" % CONJUNTO_FIXO)

    # as linhas dos ataques: cada uma com o que se espera
    valores = marcas()
    errados_do_ataque: list[str] = []
    ataques = linhas_com_tab(CONJUNTO_FIXO / "linhas-dos-ataques.txt")
    for numero, (esperado, molde) in enumerate(ataques, 1):
        linha = preencher(molde, valores)
        barrou = bool(segredos.achar(linha))
        avisou = bool(possiveis(linha)) if possiveis is not None else False
        visto = "barra" if barrou else ("avisa" if avisou else "passa")
        if visto != esperado and not (esperado == "passa" and not barrou):  # `passa` só exige não barrar; o aviso pode vir
            errados_do_ataque.append("linha %d de linhas-dos-ataques.txt: devia %s, hoje %s — %s" % (numero, esperado, visto, molde))
    if errados_do_ataque:
        falhas.append("%d linha(s) dos ataques fora do esperado" % len(errados_do_ataque))

    tempo = time.monotonic() - inicio
    total_de_linhas = sum(texto.count("\n") for _, texto in montes)
    print("  código lido: %d linhas comuns em %d linguagens, %d arquivos de licença livre e %d linhas do produto (%d linhas no total)"
          % (sum(len(v) for v in LINHAS_COMUNS.values()), len(LINHAS_COMUNS), len(arquivos), len(do_produto), total_de_linhas))
    print("  linhas dos ataques: %d, fora do esperado: %d" % (len(ataques), len(errados_do_ataque)))
    for e in errados_do_ataque:
        print("    ATAQUE — " + e)
    print("  recusas: %d" % len(recusas))
    for r in recusas[:30]:
        print("    RECUSA — " + r)
    if len(recusas) > 30:
        print("    ... e mais %d" % (len(recusas) - 30))
    if possiveis is not None:
        print("  avisos de possiveis_segredos (só aviso, não barram): %d" % len(avisos))
        for a in avisos[:AVISOS_MOSTRADOS]:
            print("    aviso — " + a)
        if len(avisos) > AVISOS_MOSTRADOS:
            print("    ... e mais %d" % (len(avisos) - AVISOS_MOSTRADOS))
    print("  tempo: %.1f s%s" % (tempo, " (passou de 1 minuto)" if tempo > LIMITE_DE_TEMPO else ""))
    if tempo > LIMITE_DE_TEMPO:
        falhas.append("levou %.1f s, mais de 1 minuto" % tempo)
    if falhas:
        print("CÓDIGO REAL SEM RECUSA FALHOU — " + "; ".join(falhas))
        return 1
    print("CÓDIGO REAL SEM RECUSA OK — zero recusa em %d linhas e as %d linhas dos ataques como o esperado" % (total_de_linhas, len(ataques)))
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
