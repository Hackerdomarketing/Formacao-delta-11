import json, os, re, subprocess, sys
from pathlib import Path

PASTA = Path(__file__).resolve().parent
GIT = (PASTA / "git-de-verdade").read_text(encoding="utf-8").strip()
REDE = {"ls-remote", "fetch", "push", "pull", "clone"}
COM_VALOR = {"-c", "-C", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
args = sys.argv[1:]
globais, i = [], 0
while i < len(args) and args[i].startswith("-"):
    globais.append(args[i])
    if args[i] in COM_VALOR:
        globais.append(args[i + 1])
        i += 1
    i += 1
sub = args[i] if i < len(args) else ""
resto = args[i + 1:]
if sub not in REDE:
    os.execv(GIT, [GIT, *args])


def de_verdade(*a, entrada=None):
    return subprocess.run([GIT, *globais, *a], capture_output=True, text=True, input=entrada)


alvo = next((a for a in resto if not a.startswith("-")), "origin")
if re.search(r"[:/\\]", alvo):
    cru = url = alvo
else:
    cru = de_verdade("config", "--get", "remote.%s.url" % alvo).stdout.strip()
    url = de_verdade("remote", "get-url", alvo).stdout.strip()
if not url:
    os.execv(GIT, [GIT, *args])


def normalizar(u):
    m = re.match(r"^https?://(?:[^/@]+@)?([^/:]+)(?::\d+)?/(.+?)(?:\.git)?/?$", u)
    if m:
        return "https", m.group(1).lower(), m.group(2)
    m = re.match(r"^ssh://(?:[^@/]+@)?([^/:]+)(?::\d+)?/(.+?)(?:\.git)?/?$", u) or re.match(r"^(?:[^@/:]+@)?([^/:]{2,}):(?!/)(.+?)(?:\.git)?/?$", u)
    if m:
        return "ssh", m.group(1).lower(), m.group(2)
    return None


forma = normalizar(url)
if forma is None:  # uma pasta deste computador: o git de verdade
    os.execv(GIT, [GIT, *args])
meio, maquina, caminho = forma
if meio == "ssh":  # o apelido do ~/.ssh/config vira a máquina de verdade, como o ssh faz
    visto = subprocess.run(["ssh", "-G", maquina], capture_output=True, text=True)
    achada = re.search(r"^hostname\s+(\S+)", visto.stdout, re.M)
    if achada:
        maquina = achada.group(1).lower()
enderecos = json.loads((PASTA / "enderecos.json").read_text(encoding="utf-8"))
cenario = (PASTA / "cenario").read_text(encoding="utf-8").strip() if (PASTA / "cenario").is_file() else ""
if meio == "ssh":
    com_login = True
else:
    ambiente = {k: v for k, v in os.environ.items() if k not in ("GIT_ASKPASS", "SSH_ASKPASS")}
    ambiente.update(GIT_TERMINAL_PROMPT="0", GIT_CONFIG_GLOBAL=str(PASTA / "gitconfig-do-computador"), GIT_CONFIG_NOSYSTEM="1")
    pedido = subprocess.run([GIT, *globais, "credential", "fill"], capture_output=True, text=True, input="url=%s\n\n" % url, env=ambiente)
    com_login = pedido.returncode == 0 and bool(re.search(r"^password=.+$", pedido.stdout, re.M))
chave = "%s:%s/%s" % (meio, maquina, caminho)
destino = enderecos.get(chave)
with open(PASTA / "chamadas", "a", encoding="utf-8") as registro:
    registro.write(json.dumps({"sub": sub, "login": com_login, "url": url, "chave": chave}) + "\n")
if cenario == "sem-internet" or destino is None:
    if meio == "ssh":
        sys.stderr.write("ssh: Could not resolve hostname %s: nodename nor servname provided, or not known\nfatal: Could not read from remote repository.\n" % maquina)
    else:
        sys.stderr.write("fatal: unable to access '%s/': Could not resolve host: %s\n" % (url, maquina))
    sys.exit(128)
if not com_login and (sub == "push" or not destino["publico"]):
    sys.stderr.write("fatal: could not read Username for 'https://%s': terminal prompts disabled\n" % maquina)
    sys.exit(128)
troca = ["-c", "protocol.file.allow=always"]
for forma_escrita in {cru, url}:
    if forma_escrita:
        troca += ["-c", "url.%s.insteadOf=%s" % (destino["bare"], forma_escrita)]
os.execv(GIT, [GIT, *troca, *args])
