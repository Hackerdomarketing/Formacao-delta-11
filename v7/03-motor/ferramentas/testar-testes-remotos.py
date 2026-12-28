#!/usr/bin/env python3
"""Testes da entrega em outra máquina. Só produtos temporários e serviços simulados.
Uso: python3 -I -B v7/03-motor/ferramentas/testar-testes-remotos.py
"""
from __future__ import annotations

import base64
import hashlib
import importlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

MOTOR = Path(__file__).resolve().parents[1]
GANCHOS = MOTOR / "ganchos"
PORTAS = GANCHOS / "portas-do-atlas.py"
sys.path.insert(0, str(GANCHOS))

MAQUINA = "pulso@teste.invalid"
SSH = ("ssh", MAQUINA)
GITHUB = ("github", "exemplo/privado")
UBICLOUD = ("ubicloud", "exemplo/privado", "projeto-pulso")
CHAVES = {
    "DELTA11_SSH_CHAVE": "-----BEGIN OPENSSH " + "PRIVATE KEY-----\n" + "ZmljdGljaW9z" * 5 + "\n-----END OPENSSH PRIVATE KEY-----",
    "DELTA11_SSH_HOST": "teste.invalid ssh-ed25519 " + base64.b64encode(b"\0\0\0\x0bssh-ed25519\0\0\0 " + b"X" * 32).decode(),
    "DELTA11_GITHUB_TOKEN": "github-do-pulso-sem-valor",
    "DELTA11_UBICLOUD_TOKEN": "ubicloud-do-pulso-sem-valor",
}
NOVO = "src/novo.py"
CODIGO = 'print("versão candidata")\n'.encode()
COMANDOS = {"testar": "python -m unittest", "testes": "tests/", "sistemas": "linux"}


def escrever(pasta, nome, dados):
    arquivo = pasta / nome
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_bytes(dados if isinstance(dados, bytes) else dados.encode())


class Produto(unittest.TestCase):
    def setUp(self):
        self.contexto = ExitStack()
        self.addCleanup(self.contexto.close)
        self.base = Path(self.contexto.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.raiz = self.base / "produto"
        self.raiz.mkdir()
        self.copia = self.base / "candidata"
        escrever(self.copia, NOVO, CODIGO)
        escrever(self.base, ".pulso-de-mentira", "")
        ambiente = dict(HOME=str(self.base), USERPROFILE=str(self.base), DELTA11_PULSO_CASA=str(self.base),
                        DELTA11_ESPACO_LIVRE_MIN="0", PATH=str(self.base))
        if os.name == "nt":
            ambiente["SystemRoot"] = os.environ["SystemRoot"]
        self.contexto.enter_context(patch.dict(os.environ, ambiente, clear=True))


class Cofre(Produto):
    def test_chave_com_preenchimento_fica_inteira(self):
        import segredos
        pasta = self.raiz / ".delta-11/cofre"
        pasta.mkdir(exist_ok=True, parents=True)
        exemplos = {"DELTA11_SSH_CHAVE": "abertura\nZmljdGljaW8=\nfim", "DELTA11_GITHUB_TOKEN": "amostra="}
        for nome, valor in exemplos.items():
            (pasta / nome).write_text(valor + "\n", encoding="utf-8")
        self.assertEqual(segredos.cofre(self.raiz), exemplos)


class PortaDoAtlas(Produto):
    def test_estado_inicial_pela_linha_de_comando_sem_cofre(self):
        feito = subprocess.run([sys.executable, "-I", "-B", str(PORTAS), "testes", "estado"],
                               cwd=self.raiz, capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(feito.returncode, 0, (feito.stdout + feito.stderr).splitlines()[:1])
        self.assertRegex(feito.stdout.lower(), r"local|neste computador|no próprio computador")

    def test_so_atlas_configura_e_autoriza(self):
        import trava
        mapa = json.loads((MOTOR / "agentes/lugares.json").read_text(encoding="utf-8"))
        escrever(self.raiz, ".claude/hooks/delta-11/portas-do-atlas.py", PORTAS.read_bytes())
        for args in (SSH, GITHUB, UBICLOUD, ("autorizar",)):
            comando = " ".join((mapa["portas_do_atlas"], "testes", *args, "--pode"))
            trava.conferir_terminal(mapa, "atlas", comando, self.raiz, self.raiz, self.raiz)
            for papel in ("cronos", "back", "front"):
                with self.subTest(args=args, papel=papel), self.assertRaises(trava.Recusa):
                    trava.conferir_terminal(mapa, papel, comando, self.raiz, self.raiz, self.raiz)


class Remotos(Produto):
    def setUp(self):
        super().setUp()
        self.contexto.callback(os.chdir, Path.cwd())
        os.chdir(self.raiz)
        self.saida = io.StringIO()
        self.contexto.enter_context(redirect_stdout(self.saida))
        self.contexto.enter_context(redirect_stderr(self.saida))
        for operacao in ("socket.getaddrinfo", "socket.socket.connect", "subprocess.Popen"):
            self.contexto.enter_context(patch(operacao, side_effect=AssertionError("acesso externo no pulso")))
        self.assertIsNotNone(importlib.util.find_spec("testes_remotos"), "Falta a opção de testar a candidata em outra máquina.")
        self.motor = importlib.import_module("testes_remotos")
        self.cofre = self.raiz / ".delta-11/cofre"
        for nome, valor in CHAVES.items():
            escrever(self.cofre, nome, valor)
        self.preparacoes, self.envios = [], []
        self.recibo = {}
        self.enviar_pelo_provedor = self.motor.enviar_github
        self.contexto.enter_context(patch.object(self.motor, "preparar_github", self.preparar))
        for servico in ("ssh", "github"):
            def enviar(config, segredos, pacote, revalidar=None, tipo=servico):
                if revalidar:
                    revalidar()
                self.envios.append((tipo, pacote))
                if isinstance(self.recibo, Exception):
                    raise self.recibo
                if isinstance(self.recibo, bytes):
                    return self.recibo
                prova = {"id": json.loads(pacote)["id"], "sha256": hashlib.sha256(pacote).hexdigest(),
                         "ok": True, "capturas": {}}
                prova.update(self.recibo)
                return json.dumps(prova).encode()
            self.contexto.enter_context(patch.object(self.motor, "enviar_" + servico, enviar))
        self.addCleanup(self.sem_segredo_na_saida)

    def preparar(self, config, segredos):
        self.preparacoes.append(config)

    def sem_segredo_na_saida(self):
        for segredo in CHAVES.values():
            self.assertNotIn(segredo, self.saida.getvalue())
        for caminho in self.raiz.rglob("*"):
            if caminho.is_file() and self.cofre not in caminho.parents:
                for segredo in CHAVES.values():
                    self.assertNotIn(segredo.encode(), caminho.read_bytes(), caminho.name)

    def porta(self, *args, aceita=True):
        self.sem_segredo_na_saida()
        self.saida.truncate(0)
        self.saida.seek(0)
        codigo = self.motor.porta(self.raiz, list(args))
        self.sem_segredo_na_saida()
        self.assertIsInstance(codigo, int)
        self.assertEqual(codigo == 0, aceita, self.saida.getvalue())

    def executar(self, **mais):
        return self.motor.executar(self.raiz, self.copia, {**COMANDOS, **mais})

    def recusar(self, **mais):
        with self.assertRaises(self.motor.RecusaRemota) as falha:
            self.executar(**mais)
        for valor in CHAVES.values():
            self.assertNotIn(valor, str(falha.exception))

    def test_padrao_e_volta_local_sem_rede(self):
        self.assertEqual(self.motor.chave(self.raiz), "")
        self.assertIs(self.executar(), False)
        self.porta(*SSH, "--pode")
        self.porta("estado")
        self.assertIn("ssh", self.saida.getvalue().lower())
        self.porta("local")
        self.assertEqual(self.motor.chave(self.raiz), "")
        self.assertIs(self.executar(), False)
        self.assertEqual((self.preparacoes, self.envios), ([], []))

    def test_porta_configura_no_cofre_do_produto_atual(self):
        portas = importlib.import_module("portas-do-atlas")
        antes = set(self.cofre.rglob("*"))
        self.assertEqual(portas.main(["testes", *SSH, "--pode"]), 0)
        self.assertTrue(self.motor.chave(self.raiz))
        self.assertTrue(set(self.cofre.rglob("*")) - antes)
        self.assertEqual(self.motor.chave(self.copia), "")
        self.assertFalse(self.envios)

    def test_sem_pode_ou_com_destino_invalido_nao_configura(self):
        for args in (SSH, GITHUB, UBICLOUD, ("ssh", "-oProxyCommand=x", "--pode"),
                     ("ssh", MAQUINA + ";outro", "--pode"), ("github", "../privado", "--pode"),
                     ("ubicloud", GITHUB[1], "fora/projeto", "--pode"), (*SSH, "--pode", "mais")):
            with self.subTest(args=args):
                self.porta(*args, aceita=False)
                self.assertEqual(self.motor.chave(self.raiz), "")
        self.assertEqual((self.preparacoes, self.envios), ([], []))

    def test_variavel_de_ambiente_nao_substitui_cofre(self):
        self.cofre.rename(self.base / "guardado")
        with patch.dict(os.environ, CHAVES):
            for destino in (SSH, GITHUB, UBICLOUD):
                with self.subTest(destino=destino):
                    self.porta(*destino, "--pode", aceita=False)
                    self.assertEqual(self.motor.chave(self.raiz), "")
        self.assertEqual(self.preparacoes, [])

    def test_destino_e_configuracao_separam_resultados(self):
        chaves = set()
        for destino in (SSH, ("ssh", "outra@teste.invalid"), GITHUB, ("github", "exemplo/outro"), UBICLOUD):
            self.porta(*destino, "--pode")
            chave = self.motor.chave(self.raiz)
            self.assertTrue(chave)
            self.assertNotIn(chave, chaves)
            self.assertEqual(chave, self.motor.chave(self.raiz))
            chaves.add(chave)
        self.assertEqual(len(self.preparacoes), 3)
        self.assertFalse(self.envios)

    def test_autorizacao_paga_so_serve_uma_vez_inclusive_com_falha(self):
        for destino in (GITHUB, UBICLOUD):
            with self.subTest(destino=destino):
                self.envios.clear()
                self.recibo = {}
                self.porta(*destino, "--pode")
                self.porta("autorizar", aceita=False)
                self.recusar()
                self.assertFalse(self.envios)
                self.porta("autorizar", "--pode")
                self.assertIs(self.executar(), True)
                self.recusar()
                self.assertEqual([s for s, _ in self.envios], ["github"])
                self.porta("autorizar", "--pode")
                self.recibo = OSError(CHAVES["DELTA11_GITHUB_TOKEN"])
                self.recusar()
                self.recibo = {}
                self.recusar()
                self.assertEqual(len(self.envios), 2)

    def test_autorizacao_nao_acompanha_troca_de_destino(self):
        self.porta(*GITHUB, "--pode")
        self.porta("autorizar", "--pode")
        self.porta(*UBICLOUD, "--pode")
        self.recusar()
        self.assertFalse(self.envios)

    def test_revalida_antes_do_envio_e_antes_do_disparo_pago(self):
        import provedores_remotos as provedor

        # O provedor de verdade prepara e retira o ramo. Só o serviço e o relógio são simulados.
        def api(metodo, url, token, dados=None):
            if metodo == "POST" and url.endswith("/git/refs"):
                eventos.append("ramo")
                resposta = {"ref": dados["ref"], "object": {"sha": dados["sha"]}}
            elif metodo == "PUT":
                eventos.append("envio")
                resposta = {"commit": {"sha": "b" * 40}}
            elif metodo == "DELETE":
                eventos.append("retirada")
                return {}
            else:
                eventos.append("disparo" if url.endswith("/dispatches") else "inesperado")
                return {}
            if eventos[-1] == momento:
                if mudanca == "prazo":
                    agora.return_value += 305
                else:
                    self.porta("local")
            return resposta

        with patch.object(self.motor, "enviar_github", self.enviar_pelo_provedor), \
                patch.object(provedor, "preparar_github", return_value="a" * 40), \
                patch.object(provedor, "api", api), patch.object(self.motor.time, "time") as agora:
            for momento in ("ramo", "envio"):
                for mudanca in ("prazo", "destino"):
                    with self.subTest(depois_de=momento, mudou=mudanca):
                        eventos = []
                        agora.return_value = 1
                        self.porta(*GITHUB, "--pode")
                        self.porta("autorizar", "--pode")
                        self.recusar()
                        self.assertEqual(eventos, ["ramo", "retirada"] if momento == "ramo" else
                                         ["ramo", "envio", "retirada"])
                        if mudanca == "prazo":
                            agora.return_value = 2
                            self.recusar()
                            self.assertEqual(eventos.count("ramo"), 1)
                        else:
                            self.assertEqual(self.motor.chave(self.raiz), "")

    def test_material_interno_da_raiz_nao_viaja_com_codigo_e_testes(self):
        self.porta(*SSH, "--pode")
        escrever(self.copia, "tests/test_novo.py", "assert True")
        for nome in (".agents/skills/exemplo.md", "referencias/estudo.md",
                     ".AGENTS/privado.md", "Referencias/pessoal.md"):
            escrever(self.copia, nome, "só para o dono")
        self.assertIs(self.executar(), True)
        [(_, pacote)] = self.envios
        self.assertEqual(set(json.loads(pacote)["arquivos"]), {NOVO, "tests/test_novo.py"})

    def test_candidata_sem_commit_e_sem_ambientes_cofre_ou_motor(self):
        self.porta(*SSH, "--pode")
        escrever(self.raiz, NOVO, "conteúdo diferente na pasta principal")
        for nome in (".env", "app/.ENV.production", ".delta-11/cofre/acesso", ".delta-11/quadro/linha.md",
                     ".git/config", ".claude/hooks/motor.py"):
            escrever(self.copia, nome, "reservado-ao-computador")
        self.assertIs(self.executar(vermelho="python sentinela.py"), True)
        [(destino, pacote)] = self.envios
        self.assertEqual(destino, "ssh")
        dados = json.loads(pacote.decode())
        self.assertEqual(base64.b64decode(dados["arquivos"][NOVO], validate=True), CODIGO)
        self.assertEqual(set(dados["arquivos"]), {NOVO})
        self.assertEqual(dados["comandos"]["testar"], "python -m unittest")
        self.assertEqual(dados["comandos"]["vermelho"], "python sentinela.py")
        for valor in CHAVES.values():
            self.assertNotIn(valor.encode(), pacote)

    def test_nunca_manda_publicacao_ou_fluxo_do_site_publicado(self):
        self.porta(*SSH, "--pode")
        dados = {"publicar": "publicar-site", "publicado": "destino", "fluxo-principal": "testar-publicado",
                 "chave-de-publicar": "ACESSO", "ambiente": ["local"], "padronizar": ["padrao"]}
        self.assertIs(self.executar(**dados), True)
        comandos = json.loads(self.envios[0][1])["comandos"]
        self.assertTrue(comandos.keys().isdisjoint(dados))
        self.assertEqual(comandos["testar"], "python -m unittest")

    def test_arquivo_de_credencial_fica_fora_ou_barra_antes_do_envio(self):
        self.porta(*SSH, "--pode")
        for nome in ("app/credentials.json", "privado.PEM", "servidor.key"):
            with self.subTest(nome=nome):
                escrever(self.copia, nome, "material reservado")
                self.envios.clear()
                try:
                    self.assertIs(self.executar(), True)
                except self.motor.RecusaRemota:
                    self.assertFalse(self.envios)
                else:
                    self.assertNotIn(nome, json.loads(self.envios[0][1])["arquivos"])
                (self.copia / nome).rename(self.base / Path(nome).name)

    def test_segredo_no_codigo_ou_no_comando_barra_antes_do_envio(self):
        self.porta(*SSH, "--pode")
        # 28/12 (v7.1.23): um valor de enfeite (`ghp_XXXX…`) passou a não barrar (seção 3 do plano do alarme falso); o formato é o mesmo,
        # com letras e números variados.
        for segredo in (CHAVES["DELTA11_GITHUB_TOKEN"], "ghp_" + "aB3" * 12):
            with self.subTest(formato=segredo[:3]):
                escrever(self.copia, NOVO, segredo)
                self.recusar()
                self.assertNotIn(segredo, self.saida.getvalue())
        escrever(self.copia, NOVO, CODIGO)
        self.recusar(testar="python testar.py --token " + CHAVES["DELTA11_UBICLOUD_TOKEN"])
        self.assertFalse(self.envios)

    def test_atalho_para_fora_barra_antes_do_envio(self):
        self.porta(*SSH, "--pode")
        escrever(self.base, "externo", "dado privado")
        try:
            (self.copia / "atalho").symlink_to(self.base / "externo")
        except OSError as erro:
            if os.name == "nt" and getattr(erro, "winerror", None) == 1314:
                self.skipTest("Windows sem permissão de criar links simbólicos")
            raise
        self.recusar()
        self.assertFalse(self.envios)

    def test_recibo_invalido_ou_reprovado_recusa_a_entrega(self):
        self.porta(*SSH, "--pode")
        for recibo in (b"", b"{}", b"{", {"id": "outra-rodada"}, {"sha256": "0" * 64},
                       {"ok": False}, {"ok": 1}, {"ok": "true"}):
            with self.subTest(recibo=recibo):
                self.recibo = recibo
                self.recusar()

    def test_mesmo_codigo_em_duas_rodadas_nao_reutiliza_identificador(self):
        self.porta(*SSH, "--pode")
        self.assertIs(self.executar(), True)
        self.assertIs(self.executar(), True)
        ids = [json.loads(pacote)["id"] for _, pacote in self.envios]
        self.assertEqual(len(ids), 2)
        self.assertTrue(all(ids))
        self.assertNotEqual(ids[0], ids[1])

    def test_capturas_voltam_para_a_copia_sem_sair_da_pasta(self):
        self.porta(*SSH, "--pode")
        foto = "cliques-inicio.json"
        self.recibo = {"capturas": {foto: "e30="}}
        self.assertIs(self.executar(capturas="python fotos.py"), True)
        pasta = self.copia / "test-results/capturas"
        self.assertEqual((pasta / foto).read_bytes(), b"{}")
        for nome in ("../fora.json", r"..\fora.json", str(self.base / "fora.json")):
            with self.subTest(nome=nome):
                self.recibo = {"capturas": {nome: "e30="}}
                self.recusar(capturas="python fotos.py")
                self.assertFalse((pasta.parent / "fora.json").exists())
                self.assertFalse((self.base / "fora.json").exists())

    def esteira(self):
        # Como em testar-esteira.py, carregar até antes da execução do programa.
        # O git só diria a raiz. Manter a limpeza da esteira dentro do temporário.
        instalados = self.raiz / ".claude/hooks/delta-11"
        shutil.copytree(GANCHOS, instalados)
        shutil.copytree(MOTOR / "sistemas", instalados / "sistemas")
        fonte = MOTOR / "esteira/esteira.py"
        programa = fonte.read_text(encoding="utf-8")
        e = ModuleType("esteira_do_pulso")
        e.__file__ = str(fonte)
        git = subprocess.CompletedProcess(["git"], 0, str(self.raiz))
        with patch("subprocess.run", return_value=git), patch.object(tempfile, "tempdir", str(self.base)):
            exec(compile(programa[:programa.index("\nif sys.stdout is not None:\n")], str(fonte), "exec"), e.__dict__)
        e.ARMAZEM_PRONTO[:] = [None]
        e.versao_do_codigo = lambda arvore: "mesma-candidata"
        e.dizer = print
        self.locais = []

        def caixa(copia, comando, env):
            self.locais.append(comando)
            return 0, ""

        e.na_caixa = caixa
        return e

    def preparar_quadros(self):
        e = self.esteira()
        escrever(self.raiz, e.MAPA, json.dumps({"construtores": ["front"]}))
        escrever(self.raiz, e.COMANDOS, "instalar: preparar-base\ntestar: bateria-completa\n"
                 "testar-pasta: testar-recorte\ntestes: *.test.py *.spec.ts\nsistemas: linux\n"
                 "publicar: publicar-site\nfluxo-principal: visitar-publicado\n")
        escrever(self.raiz, ".delta-11/regras/enderecos.txt", "funcionalidades src/\n")
        for quadro in ("camada-4", "camada-5", "funcionalidade-agenda"):
            pasta = self.raiz / ".delta-11/quadro" / quadro
            escrever(pasta, "quadro.md", "Situação: aberto\n")
            escrever(pasta, "linhas/front-1.md", "Situação: trabalhando\n")
        for nome in ("agenda", "comum", "parada"):
            escrever(self.raiz, "src/%s/soma.test.py" % nome, "assert True")
        escrever(self.raiz, "src/comum/novo.py", CODIGO)
        escrever(self.raiz, "src/agenda/altera.py", "alteração da equipe")
        escrever(self.raiz, "referencias/anotacao.md", "privado")
        escrever(self.raiz, "src/ignorado.py", "sem controle do Git")
        def git(*args, **kwargs):
            if "ls-files" in args:
                if "--ignored" in args:
                    return 0, "src/fora.py\0"
                self.assertTrue({"-z", "--cached", "--others", "--exclude-standard"}.issubset(args))
                escrever(self.raiz, "src/fora.py", "ignorado que já estava no histórico")
                return 0, "".join(p.relative_to(self.raiz).as_posix() + "\0" for p in self.raiz.rglob("*")
                                  if p.is_file() and p.name != "ignorado.py")
            return 0, "?? src/comum/novo.py\0 M src/agenda/altera.py\0"
        e.git = git
        return e

    def test_quadro_remoto_instala_e_testa_a_mesa_pelo_recorte_do_quadro(self):
        import executor_remoto
        e = self.preparar_quadros()
        self.porta(*SSH, "--pode")

        def destino(config, segredos, pacote, revalidar=None):
            self.envios.append((config["alvo"], json.loads(pacote)))
            return executor_remoto.executar(pacote)

        for quadro, previsto, proibidos in (
                ("camada-4", "bateria-completa", ["testar-recorte"]),
                ("camada-5", "src/comum", ["bateria-completa", "src/agenda", "src/parada"]),
                ("funcionalidade-agenda", "src/agenda", ["bateria-completa", "src/comum", "src/parada"])):
            with self.subTest(quadro=quadro), patch.object(self.motor, "enviar_ssh", destino), \
                    patch.object(executor_remoto, "rodar", return_value=True) as rodar:
                self.envios.clear()
                self.locais.clear()
                with self.assertRaises(e.TestesDaPastaPassaram):
                    e.comando_testar_quadro("front", [".delta-11/quadro/" + quadro])
                self.assertFalse(self.locais, self.locais)
                [(alvo, dados)] = self.envios
                self.assertEqual(alvo, MAQUINA)
                arquivos = dados["arquivos"]
                self.assertNotIn("src/ignorado.py", arquivos)
                self.assertNotIn("src/fora.py", arquivos)
                alterado = "src/agenda/altera.py" if quadro.startswith("funcionalidade-") else "src/comum/novo.py"
                self.assertEqual(base64.b64decode(arquivos[alterado]), (self.raiz / alterado).read_bytes())
                self.assertFalse(any(n.startswith((".delta-11/", ".claude/", "referencias/")) for n in arquivos))
                comandos = [chamada.args[0] for chamada in rodar.call_args_list]
                self.assertEqual(comandos[:1], ["preparar-base"])
                executados = "\n".join(comandos[1:])
                self.assertIn(previsto, executados)
                if quadro != "camada-4":
                    self.assertIn("testar-recorte", executados)
                for outro in proibidos + ["publicar-site", "visitar-publicado"]:
                    self.assertNotIn(outro, executados)

    def test_quadro_pago_precisa_de_autorizacao_propria_e_nao_repete_local(self):
        e = self.preparar_quadros()
        self.porta(*UBICLOUD, "--pode")
        endereco = [".delta-11/quadro/camada-5"]
        with self.assertRaises(e.TestesDaPastaReprovaram):
            e.comando_testar_quadro("front", endereco)
        self.assertFalse(self.envios)
        self.porta("autorizar", "--pode")
        self.recibo = {"ok": False}
        with self.assertRaises(e.TestesDaPastaReprovaram):
            e.comando_testar_quadro("front", endereco)
        self.recibo = {}
        with self.assertRaises(e.TestesDaPastaReprovaram):
            e.comando_testar_quadro("front", endereco)
        self.assertFalse(self.locais)
        self.assertEqual([tipo for tipo, _ in self.envios], ["github"])

    def test_cache_da_esteira_nao_reaproveita_local_em_outro_destino(self):
        e = self.esteira()
        local = e.chave_dos_testes("arvore", str(self.copia))
        e.guardar_os_testes_que_passaram(local, str(self.copia))
        self.assertTrue(e.testes_ja_passaram(local, str(self.copia)))
        self.porta(*SSH, "--pode")
        remota = e.chave_dos_testes("arvore", str(self.copia))
        self.assertNotEqual(local, remota)
        self.assertFalse(e.testes_ja_passaram(remota, str(self.copia)))

    def test_esteira_mantem_montagem_para_publicar_sem_repetir_testes(self):
        e = self.esteira()
        self.porta(*SSH, "--pode")
        comandos = dict(COMANDOS, instalar="instalar", montar="montar", publicar="publicar-site", publicado="dist")
        e.montar_e_testar(str(self.copia), comandos)
        self.assertEqual(self.locais, ["instalar", "montar"])
        self.assertEqual(len(self.envios), 1)
        e.montar_e_testar(str(self.copia), comandos, so_montar=True)
        self.assertEqual(self.locais, ["instalar", "montar"] * 2)
        self.assertEqual(len(self.envios), 1)

    def test_esteira_recusa_falha_remota_sem_testar_localmente(self):
        e = self.esteira()
        e.montar_e_testar(str(self.copia), COMANDOS.copy())
        self.assertEqual(self.locais, ["python -m unittest"])
        self.locais.clear()
        self.porta(*SSH, "--pode")
        self.recibo = {"ok": False}
        with self.assertRaises(e.Recusa):
            e.montar_e_testar(str(self.copia), COMANDOS.copy())
        self.assertFalse(self.locais)
        self.assertEqual(len(self.envios), 1)


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    unittest.main(verbosity=2)
