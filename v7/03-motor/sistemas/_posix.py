"""O que o Mac e a máquina Linux da automação do GitHub fazem igual: perguntar ao sistema pelos processos com o `ps` e pelo sinal 0. Os dois usam este
arquivo; o Windows, não (lá o sinal 0 encerra o processo, e não há `ps`). O código é o que estava espalhado pelo tradutor do
Claude Code, pelo registro de CRONOS, pela esteira e pelo instalador, sem mudar nada."""
from __future__ import annotations

import os
import subprocess


def comando_do_python() -> str:
    return "python3"


def processo_existe(pid: int, se_nao_puder_dizer: bool = True) -> bool:
    """O processo existe (sinal 0). Se o sistema nega o sinal por outra razão (o processo é de outro usuário), devolve
    `se_nao_puder_dizer`: a esteira conta como vivo, o tradutor do Claude Code, como morto."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return se_nao_puder_dizer
    return True


def nome_do_processo(pid: int) -> str:
    """O programa do processo (`ps -o comm=`), como o `ps` o diz; vazio se não achou."""
    return subprocess.run(["ps", "-o", "comm=", "-p", str(pid)], capture_output=True, text=True, encoding="utf-8").stdout.strip()


def ancestral_chamado(nome: str) -> int:
    """O primeiro ancestral deste processo cujo programa se chama `nome` (até 8 níveis acima); 0 se não achou."""
    pid = os.getpid()
    for _ in range(8):
        saida = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True, text=True, encoding="utf-8").stdout.strip()
        if not saida:
            return 0
        pai, _, _ = saida.partition(" ")
        pid = int(pai)
        if pid <= 1:
            return 0
        if os.path.basename(nome_do_processo(pid)) == nome:
            return pid
    return 0


def inicio_do_processo(pid: int | str) -> str:
    """A hora em que o processo começou, do jeito do `ps -o lstart=` (para distinguir um número de processo reaproveitado);
    vazio se o processo não existe. Sem o `ps` (dentro de uma caixa), levanta OSError: quem chama decide."""
    return subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, encoding="utf-8").stdout.strip()


# ----- Etapa 3W — o que a esteira, a caixa e o servidor pedem à gaveta, para o mesmo código rodar no Windows -----
def travar_arquivo(arquivo) -> None:
    """Trava o arquivo aberto, esperando até conseguir (uma esteira por vez no commit)."""
    import fcntl
    fcntl.flock(arquivo, fcntl.LOCK_EX)


def destravar_arquivo(arquivo) -> None:
    import fcntl
    fcntl.flock(arquivo, fcntl.LOCK_UN)


def sinais_de_encerramento() -> tuple:
    """Os sinais que encerram o programa com limpeza (no Windows não há `SIGHUP`)."""
    import signal
    return (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)


def substituir_processo(argumentos: list[str]) -> None:
    """Roda o programa no lugar deste (nunca volta)."""
    os.execvp(argumentos[0], argumentos)
