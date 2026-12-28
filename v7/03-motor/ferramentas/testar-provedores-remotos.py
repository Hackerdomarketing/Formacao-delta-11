#!/usr/bin/env python3
"""Pulso sem rede dos provedores e do executor. Só o Python dos testes sintéticos roda de verdade."""
import base64
import hashlib
import importlib
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

GANCHOS = Path(__file__).resolve().parents[1] / "ganchos"
sys.path.insert(0, str(GANCHOS))
ID = "ab12" * 8
RAMO = "delta11-" + ID
REPO = "Oficina/provas"
URL = "https://api.github.com/repos/" + REPO
UBI = "https://api.ubicloud.com/project/projeto01/github/oficina/repository"
FLUXO = ".github/workflows/delta11.yml"
BASE, SHA = "1" * 40, "2" * 40
SEGREDOS = {
    "DELTA11_GITHUB_TOKEN": "amostra-github-privada",
    "DELTA11_UBICLOUD_TOKEN": "amostra-ubicloud-privada",
    "DELTA11_SSH_CHAVE": "amostra-ssh-privada",
    "DELTA11_SSH_HOST": "estacao.invalid ssh-ed25519 YW1vc3RyYQ==",
}
RECUSA = (ValueError, RuntimeError)


def b64(texto):
    return base64.b64encode(texto.encode("utf-8")).decode("ascii")


def comando_python(arquivo):
    return ("& " if os.name == "nt" else "") + '"%s" -I -B "%s"' % (sys.executable, arquivo)


def pacote(teste="pass", vermelho=None, extra=None):
    arquivos = {"prova.py": b64(teste), "dados/nome.txt": b64("maçã")}
    comandos = {"testar": comando_python("prova.py")}
    if vermelho is not None:
        arquivos["sentinela.py"] = b64(vermelho)
        comandos["vermelho"] = comando_python("sentinela.py")
    arquivos.update(extra or {})
    return json.dumps({"id": ID, "arquivos": arquivos, "comandos": comandos, "executaveis": []}).encode()


PACOTE = pacote()
RESUMO = hashlib.sha256(PACOTE).hexdigest()
RECIBO = json.dumps({"id": ID, "sha256": RESUMO, "ok": True, "capturas": {}}).encode()
RODADA = {"id": 42, "head_branch": RAMO, "head_sha": SHA, "repository": {"full_name": REPO},
          "path": FLUXO, "event": "workflow_dispatch", "run_attempt": 1,
          "status": "completed", "conclusion": "success"}


class Prova(unittest.TestCase):
    def setUp(self):
        pilha = ExitStack()
        self.addCleanup(pilha.close)
        self.substituir = pilha.enter_context
        pasta = self.substituir(tempfile.TemporaryDirectory(prefix="prova-remota-"))
        self.substituir(patch.object(tempfile, "tempdir", pasta))
        self.substituir(patch("socket.getaddrinfo", side_effect=AssertionError("Consulta de rede inesperada")))
        self.substituir(patch("socket.socket.connect", side_effect=AssertionError("Conexão inesperada")))
        self.saida = io.StringIO()
        self.substituir(redirect_stdout(self.saida))
        self.substituir(redirect_stderr(self.saida))
        self.addCleanup(lambda: self.sem_segredo(self.saida.getvalue()))

    def carregar(self, nome):
        self.assertTrue((GANCHOS / (nome + ".py")).is_file(), "Falta o gancho " + nome)
        return importlib.import_module(nome)

    def sem_segredo(self, valor):
        for segredo in SEGREDOS.values():
            self.assertNotIn(segredo, str(valor))


class GitHub(Prova):
    def setUp(self):
        super().setUp()
        self.provedor = self.carregar("provedores_remotos")
        self.config = {"destino": "ubicloud", "alvo": REPO, "projeto": "projeto01"}
        self.privado = True
        self.vinculos = [{"installation_name": "oficina", "name": "provas"}]
        self.disparo = {"workflow_run_id": 42}
        self.chamadas = []
        self.workflow = self.provedor.fluxo()
        arq = io.BytesIO()
        with zipfile.ZipFile(arq, "w") as z:
            z.writestr("recibo.json", RECIBO)
        self.zip = arq.getvalue()
        self.digest = "sha256:" + hashlib.sha256(self.zip).hexdigest()
        self.download = URL + "/actions/artifacts/81/zip"
        self.substituir(patch.object(self.provedor, "api", self.api))
        self.baixar = self.substituir(patch.object(self.provedor, "baixar_artefato", return_value=self.zip))
        self.substituir(patch("subprocess.Popen", side_effect=AssertionError("Processo externo inesperado")))

    def api(self, metodo, url, token, dados=None):
        self.sem_segredo((url, dados))
        rota = url.split("?")[0]
        self.chamadas.append((metodo, rota))
        if rota == UBI:
            self.assertEqual(token, SEGREDOS["DELTA11_UBICLOUD_TOKEN"])
            self.assertEqual(metodo, "GET")
            return {"items": self.vinculos}
        self.assertEqual(token, SEGREDOS["DELTA11_GITHUB_TOKEN"])
        self.assertTrue(rota == URL or rota.startswith(URL + "/"), rota)
        caminho = rota[len(URL):]
        if metodo == "GET":
            if caminho == "":
                return {"full_name": REPO, "private": self.privado, "default_branch": "main",
                        "visibility": "private" if self.privado else "public", "archived": False}
            if caminho == "/contents/" + FLUXO:
                return {"path": FLUXO, "type": "file", "encoding": "base64", "content": b64(self.workflow)}
            if caminho in ("/git/ref/heads/main", "/git/refs/heads/main", "/branches/main", "/commits/main"):
                return {"object": {"sha": BASE}, "commit": {"sha": BASE}, "sha": BASE}
            fluxo = {"path": FLUXO, "state": "active", "id": 26}
            if caminho == "/actions/workflows":
                return {"total_count": 1, "workflows": [fluxo]}
            if caminho == "/actions/workflows/delta11.yml":
                return fluxo
            if caminho == "/actions/runs/42":
                return dict(RODADA)
            if caminho == "/actions/runs/42/artifacts":
                return {"total_count": 1, "artifacts": [{"id": 81, "name": "prova-" + ID, "expired": False,
                        "archive_download_url": self.download, "digest": self.digest, "workflow_run": {"id": 42}}]}
        if (metodo, caminho) == ("POST", "/git/refs"):
            self.assertEqual((dados["ref"], dados["sha"]), ("refs/heads/" + RAMO, BASE))
            return {"ref": dados["ref"], "object": {"sha": BASE}}
        if (metodo, caminho) == ("PUT", "/contents/pacote.json"):
            self.assertEqual(dados["branch"], RAMO)
            self.assertEqual(base64.b64decode(dados["content"]), PACOTE)
            return {"commit": {"sha": SHA}}
        if (metodo, caminho) == ("POST", "/actions/workflows/delta11.yml/dispatches"):
            self.assertEqual(dados["ref"], RAMO)
            self.assertEqual(dados["inputs"], {"id": ID, "sha256": RESUMO, "maquina": "ubicloud-standard-2"})
            return self.disparo
        if (metodo, caminho) == ("DELETE", "/git/refs/heads/" + RAMO):
            return {}
        self.fail("Pedido inesperado %s %s" % (metodo, caminho))

    def test_falha_do_servico_indica_a_rodada_sem_mostrar_a_resposta(self):
        with self.assertRaises(RECUSA) as falha:
            self.provedor.conferir_execucao(dict(RODADA, conclusion="failure"), 42, REPO, RAMO, SHA)
        self.assertEqual(getattr(falha.exception, "rodada", None), 42)

    def test_recusa_repositorio_publico_antes_de_gravar(self):
        self.privado = False
        with self.assertRaises(RECUSA) as erro:
            self.provedor.preparar_github({"destino": "github", "alvo": REPO}, SEGREDOS.copy())
        self.sem_segredo(erro.exception)
        self.assertIn(("GET", URL), self.chamadas)
        self.assertTrue(all(m == "GET" for m, _ in self.chamadas))

    def test_ubicloud_exige_dono_e_repositorio_na_mesma_instalacao(self):
        self.vinculos = [{"installation_name": "outra", "name": "provas"},
                         {"installation_name": "oficina", "name": "outro"}]
        with self.assertRaises(RECUSA) as erro:
            self.provedor.preparar_github(self.config, SEGREDOS.copy())
        self.sem_segredo(erro.exception)
        self.assertIn(("GET", UBI), self.chamadas)
        self.assertTrue(all(m == "GET" for m, _ in self.chamadas))

    def test_ubicloud_envia_a_copia_e_baixa_so_a_prova_da_rodada_disparada(self):
        self.provedor.preparar_github(self.config, SEGREDOS.copy())
        self.assertIn(("GET", UBI), self.chamadas)
        self.assertIn(("GET", URL), self.chamadas)
        self.assertIn(("GET", URL + "/contents/" + FLUXO), self.chamadas)
        self.assertTrue(all(m == "GET" for m, _ in self.chamadas))
        self.assertEqual(self.provedor.enviar_github(self.config, SEGREDOS.copy(), PACOTE), RECIBO)
        escritas = [(m, u) for m, u in self.chamadas if m != "GET"]
        self.assertEqual(escritas, [("POST", URL + "/git/refs"), ("PUT", URL + "/contents/pacote.json"),
                                    ("POST", URL + "/actions/workflows/delta11.yml/dispatches"),
                                    ("DELETE", URL + "/git/refs/heads/" + RAMO)])
        self.assertIn(("GET", URL + "/actions/runs/42"), self.chamadas)
        self.assertIn(("GET", URL + "/actions/runs/42/artifacts"), self.chamadas)
        self.baixar.assert_called_once_with(self.download, SEGREDOS["DELTA11_GITHUB_TOKEN"], self.digest)

    def test_disparo_sem_id_recusa_sem_escolher_a_ultima_rodada(self):
        self.disparo = {}
        with self.assertRaises(RECUSA):
            self.provedor.enviar_github(self.config, SEGREDOS.copy(), PACOTE)
        self.assertIn(("POST", URL + "/actions/workflows/delta11.yml/dispatches"), self.chamadas)
        self.assertFalse(any("/runs" in u for _, u in self.chamadas))
        self.baixar.assert_not_called()

    def test_mudanca_de_destino_apos_criar_ramo_impede_enviar_codigo(self):
        def revalidar():
            if ("POST", URL + "/git/refs") in self.chamadas:
                raise ValueError("Destino voltou ao modo local")

        with self.assertRaisesRegex(ValueError, "modo local"):
            self.provedor.enviar_github(self.config, SEGREDOS.copy(), PACOTE, revalidar=revalidar)
        self.assertEqual([(m, u) for m, u in self.chamadas if m != "GET"],
                         [("POST", URL + "/git/refs"), ("DELETE", URL + "/git/refs/heads/" + RAMO)])

    def test_autorizacao_vence_durante_envio_nao_dispara_e_retira_o_ramo(self):
        envio = ("PUT", URL + "/contents/pacote.json")

        def revalidar():
            agora = 305 if envio in self.chamadas else 300
            if agora >= 301:
                raise ValueError("Autorização vencida")

        with self.assertRaisesRegex(ValueError, "vencida"):
            self.provedor.enviar_github(self.config, SEGREDOS.copy(), PACOTE, revalidar=revalidar)
        self.assertEqual([(m, u) for m, u in self.chamadas if m != "GET"],
                         [("POST", URL + "/git/refs"), envio, ("DELETE", URL + "/git/refs/heads/" + RAMO)])
        self.baixar.assert_not_called()

    def test_so_aceita_o_verde_da_mesma_rodada_do_mesmo_codigo(self):
        conferir = self.provedor.conferir_execucao
        self.assertIs(conferir(RODADA.copy(), 42, REPO, RAMO, SHA), True)
        pendente = dict(RODADA, status="in_progress", conclusion=None)
        self.assertFalse(conferir(pendente, 42, REPO, RAMO, SHA))
        for troca in ({"id": 43}, {"head_sha": BASE}, {"head_branch": "main"}, {"run_attempt": 2},
                      {"repository": {"full_name": "outro/provas"}}, {"event": "push"},
                      {"path": ".github/workflows/outro.yml"}, {"conclusion": "cancelled"},
                      {"conclusion": "failure"}, {"conclusion": "skipped"}):
            with self.subTest(troca=troca), self.assertRaises(RECUSA):
                conferir(dict(RODADA, **troca), 42, REPO, RAMO, SHA)


class SSH(Prova):
    def setUp(self):
        super().setUp()
        self.provedor = self.carregar("provedores_remotos")
        self.config = {"destino": "ssh", "alvo": "aluno@estacao.invalid"}
        self.substituir(patch("subprocess.Popen", side_effect=AssertionError("SSH real")))
        self.rodar = self.substituir(patch("subprocess.run"))

    def test_confere_servidor_sem_perguntas_sem_shell_e_sem_expor_chaves(self):
        self.rodar.return_value = subprocess.CompletedProcess([], 0, RECIBO, b"")
        resposta = self.provedor.enviar_ssh(self.config, SEGREDOS.copy(), PACOTE)
        self.assertEqual(resposta, RECIBO)
        argumentos, opcoes = self.rodar.call_args
        argv = argumentos[0]
        self.assertIsInstance(argv, (list, tuple))
        self.assertIn(Path(argv[0]).name.lower(), ("ssh", "ssh.exe"))
        self.assertIn(self.config["alvo"], argv)
        self.assertFalse(opcoes.get("shell", False))
        self.assertTrue(opcoes.get("input"))
        self.sem_segredo((argv, opcoes.get("env"), opcoes["input"]))
        linha = " ".join(map(str, argv)).lower()
        for opcao in ("batchmode=yes", "stricthostkeychecking=yes", "userknownhostsfile="):
            self.assertIn(opcao, linha)

    def test_falha_de_conexao_reprova_mesmo_com_recibo_e_preserva_sigilo(self):
        erro = " ".join(SEGREDOS.values()).encode()
        self.rodar.return_value = subprocess.CompletedProcess([], 255, RECIBO, erro)
        with self.assertRaises(RECUSA) as falha:
            self.provedor.enviar_ssh(self.config, SEGREDOS.copy(), PACOTE)
        self.assertTrue(self.rodar.called)
        self.sem_segredo(falha.exception)


class Executor(Prova):
    def setUp(self):
        super().setUp()
        self.executor = self.carregar("executor_remoto")

    def executar(self, entrada, esperado):
        ambiente = dict(SEGREDOS, GITHUB_TOKEN="token-de-mentira", ACTIONS_RUNTIME_TOKEN="amostra-do-servico")
        with patch.dict(os.environ, ambiente):
            try:
                bruto = self.executor.executar(entrada)
            except RECUSA as erro:
                self.sem_segredo(erro)
                if esperado:
                    raise
                return
        self.assertIsInstance(bruto, bytes)
        self.sem_segredo(bruto)
        resposta = json.loads(bruto.decode("utf-8"))
        self.assertIs(resposta["ok"], esperado)
        if esperado:
            self.assertEqual(resposta["id"], ID)
            self.assertEqual(resposta["sha256"], hashlib.sha256(entrada).hexdigest())
            self.assertEqual(resposta["capturas"], {})
            if "sondas-navegador" not in json.loads(entrada)["comandos"]:
                self.assertNotIn("navegador-fora", resposta)
        return resposta

    def test_executa_a_copia_sem_credenciais_e_identifica_o_pacote(self):
        teste = """import os
from pathlib import Path
if Path('dados/nome.txt').read_text(encoding='utf-8') != 'maçã':
    raise SystemExit(1)
if any(k.startswith('DELTA11_') or k in ('GITHUB_TOKEN', 'ACTIONS_RUNTIME_TOKEN') for k in os.environ):
    raise SystemExit(2)
"""
        self.executar(pacote(teste), True)

    def test_comando_que_falha_reprova(self):
        self.executar(pacote("raise SystemExit(7)"), False)

    def test_sonda_de_arquivo_solto_precisa_falhar(self):
        for codigo in (0, 7):
            with self.subTest(codigo=codigo):
                dados = json.loads(pacote(extra={"solto.py": b64("raise SystemExit(%d)" % codigo)}))
                dados["comandos"]["sonda-solto"] = comando_python("solto.py")
                self.executar(json.dumps(dados).encode(), codigo != 0)

    def test_sondas_do_navegador_informam_indices_das_falhas_depois_do_teste(self):
        dados = json.loads(pacote("from pathlib import Path\nPath('testado').touch()"))
        sondas = dados["comandos"]["sondas-navegador"] = []
        for i in range(4):
            nome = "navegador %d.py" % i
            dados["arquivos"][nome] = b64("from pathlib import Path\n"
                                          "assert Path('testado').is_file()\nraise SystemExit(%d)" % (i % 2))
            sondas.append(comando_python(nome))
        resposta = self.executar(json.dumps(dados).encode(), True)
        self.assertEqual(resposta["navegador-fora"], [1, 3])

    def test_windows_usa_powershell_para_caminho_com_espaco_e_marca(self):
        comando = r'& "C:\Prova local\python.exe" prova.py "$env:DELTA11_VERMELHO"'
        pasta = Path(tempfile.gettempdir())

        def simular(argv, **opcoes):
            self.assertFalse(opcoes.get("shell", False))
            self.assertEqual(argv[0], "powershell.exe")
            self.assertIn("-NoProfile", argv)
            self.assertIn("-NonInteractive", argv)
            roteiro = base64.b64decode(argv[argv.index("-EncodedCommand") + 1]).decode("utf-16-le")
            self.assertIn(comando, roteiro)
            depois = roteiro.split(comando, 1)[1]
            self.assertIn("$?", depois)
            self.assertIn("exit $LASTEXITCODE", depois)
            opcoes["stdout"].write(opcoes["env"]["DELTA11_VERMELHO"].encode())
            return subprocess.CompletedProcess(argv, 7)

        with patch.object(self.executor, "os", SimpleNamespace(name="nt", environ={})), \
                patch("shutil.which", return_value="powershell.exe"), patch("subprocess.run", side_effect=simular):
            self.assertTrue(self.executor.rodar(comando, pasta, pasta, float("inf"), "vermelho"))

    def conferir_fotos(self, captura, fluxo):
        remoto = self.carregar("testes_remotos")
        inicio = ("from pathlib import Path\np = Path('test-results/capturas')\n"
                  "p.mkdir(parents=True, exist_ok=True)\n")
        dados = json.loads(pacote(inicio + "(p / 'cedo.json').write_text('{}')"))
        for etapa, acao in (("capturas", captura), ("fluxo-principal", fluxo)):
            arquivo = "prova de " + etapa + ".py"
            dados["arquivos"][arquivo] = b64(inicio + acao)
            dados["comandos"][etapa] = comando_python(arquivo)
        entrada = json.dumps(dados).encode()
        copia = Path(tempfile.gettempdir()).resolve()
        with patch("socket.socket") as porta:
            porta.return_value.__enter__.return_value.getsockname.return_value = ("127.0.0.1", 4000)
            resposta = self.executor.executar(entrada)
        remoto._conferir(resposta, ID, entrada, copia, dados["comandos"], set())
        return copia / "test-results" / "capturas"

    def test_foto_feita_no_teste_nao_substitui_captura_ausente(self):
        with self.assertRaisesRegex(self.carregar("testes_remotos").RecusaRemota, "capturas"):
            self.conferir_fotos("pass", "pass")
        self.assertFalse((Path(tempfile.gettempdir()) / "test-results").exists())

    def test_foto_anterior_nao_volta_junto_com_a_atual(self):
        fotos = self.conferir_fotos("(p / 'tela.json').write_text('1')", "pass")
        self.assertEqual([p.name for p in fotos.iterdir()], ["tela.json"])

    def test_fluxo_principal_nao_pode_trocar_a_foto_ja_tirada(self):
        fotos = self.conferir_fotos("(p / 'tela.json').write_text('1')", "(p / 'tela.json').write_text('2')")
        self.assertEqual((fotos / "tela.json").read_bytes(), b"1")

    def test_fluxo_principal_reprovado_nao_libera_fotos(self):
        with self.assertRaisesRegex(self.carregar("testes_remotos").RecusaRemota, "fluxo-principal"):
            self.conferir_fotos("(p / 'tela.json').write_text('1')", "raise SystemExit(7)")
        self.assertFalse((Path(tempfile.gettempdir()) / "test-results").exists())

    def test_fluxo_prepara_pnpm_so_quando_a_base_pede(self):
        base = GANCHOS.parent / "bases" / "site-ou-app-na-internet" / "esteira-comandos.txt"
        comandos = dict(linha.split(": ", 1) for linha in base.read_text(encoding="utf-8").splitlines()
                        if linha.startswith(("instalar: ", "testar: ")))
        self.assertEqual(comandos["instalar"], "pnpm install")
        fluxo = self.carregar("provedores_remotos").fluxo()
        conta = fluxo.split('sudo -H -u "$usuario" ', 1)[1].split("< pacote.json", 1)[0]
        bash, opcoes, roteiro, *parametros = shlex.split(conta)
        self.assertIn("pnpm@11", roteiro)
        self.assertEqual(parametros, ["bash", "$node_bin", "$usar_pnpm"])
        self.assertEqual(bash, "/bin/bash")
        self.assertIn("e", opcoes)
        decidir = textwrap.dedent(fluxo.split("<<'FIM_PNPM'", 1)[1].split("FIM_PNPM", 1)[0])
        if os.name == "nt":
            return  # O fluxo gerado roda em Linux.

        def programa(caminho, codigo):
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text("#!/bin/bash\nset -eu\n" + codigo, encoding="utf-8")
            caminho.chmod(0o700)

        for pedidos, ordem in [(comandos, ["instalou", "conferiu", "executou"]),
                               ({"testar": "outro"}, ["executou"])]:
            with self.subTest(pedidos=pedidos):
                casa = Path(tempfile.mkdtemp()).resolve()
                (casa / "pacote.json").write_text(json.dumps({"comandos": pedidos}), encoding="utf-8")
                usar = subprocess.run([sys.executable, "-I", "-B", "-"], input=decidir, text=True,
                                      cwd=casa, env={}, check=True, capture_output=True, timeout=5).stdout.strip()
                node = casa / "node"
                programa(node / "npm", """
[[ "$1" == install && "$*" == *"pnpm@11"* && "$*" == *"--prefix $HOME/ferramentas"* ]]
echo instalou >> "$HOME/ordem"
""")
                programa(casa / "ferramentas/bin/pnpm", """
[[ "$1" == --version && -f "$HOME/ordem" ]]
echo conferiu >> "$HOME/ordem"
""")
                programa(casa / "bin/python3", """
[[ "$*" == "-I -B executar.py" ]]
echo executou >> "$HOME/ordem"
""")
                subprocess.run([bash, opcoes, roteiro, "bash", str(node), usar], check=True, cwd=casa,
                               env={"HOME": str(casa), "PATH": str(casa / "bin")}, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
                self.assertEqual((casa / "ordem").read_text(encoding="utf-8").splitlines(), ordem)

    def test_sentinela_so_vale_se_falhar_com_a_marca(self):
        mostrar = "import os\nprint(os.environ.get('DELTA11_VERMELHO', ''))\n"
        falhar = "raise SystemExit(1)"
        for comando, ok in ((falhar, False), (mostrar, False), (mostrar + falhar, True)):
            with self.subTest(comando=comando):
                self.executar(pacote(vermelho=comando), ok)

    def test_caminho_que_sai_da_copia_e_recusado_antes_do_comando(self):
        for nome in ("../fora.txt", "..\\fora.txt"):
            with self.subTest(nome=nome):
                entrada = pacote(extra={nome: b64("fora")})
                with patch("subprocess.Popen", side_effect=AssertionError("Pacote inválido executado")):
                    self.executar(entrada, False)
                self.assertFalse((Path(tempfile.gettempdir()) / "fora.txt").exists())


if __name__ == "__main__":
    if os.name == "nt":
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    unittest.main(verbosity=2)
