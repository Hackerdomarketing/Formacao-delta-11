#!/usr/bin/env python3
"""Regressões de geração e atualização da porta Codex; só pastas descartáveis."""
import os
import sys
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
os.environ.setdefault("DELTA11_SEM_VIGIA", "1")  # as pastas de mentira dos pulsos não ligam o vigia de fora no computador

AQUI = Path(__file__).resolve().parent


def carregar(nome):
    spec = importlib.util.spec_from_file_location(nome.replace('-', '_'), AQUI / (nome + '.py'))
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


montar = carregar('montar-agentes')
instalar = carregar('instalar')
tomllib = instalar.leitor_de_toml()  # no Python 3.9 e no 3.10, sem o `tomllib`, é o `tomli` que o motor já traz


class ConfigCodex(unittest.TestCase):
    def test_no_codex_toda_familia_pensa_em_esforco_alto_independentemente_do_claude(self):
        papel = montar.tabela(montar.MOTOR / "agentes.md")[0]
        for claude in ("fable", "opus", "sonnet"):
            for codex, esforco in (("Astra", "high"), ("Sol", "high"), ("Terra", "high")):
                with self.subTest(claude=claude, codex=codex):
                    agente = {**papel, "modelo": claude, "família no Codex": codex}
                    dados = tomllib.loads(montar.texto_do_agente_do_codex(agente, [], []))
                    self.assertEqual(esforco, dados["model_reasoning_effort"])
                    self.assertIn(f"{claude.capitalize()} no Claude Code e {codex} no Codex", dados["developer_instructions"])

    def test_no_claude_code_quem_roda_no_sonnet_pensa_em_esforco_alto_e_os_outros_seguem_a_familia(self):
        papel = montar.tabela(montar.MOTOR / "agentes.md")[1]  # um agente chamado: o ATLAS não leva esforço
        for claude, codex, esforco in (("sonnet", "Sol", "high"), ("sonnet", "Terra", "high"), ("opus", "Sol", "medium"),
                                       ("opus", "Astra", "high"), ("fable", "Terra", "medium")):
            with self.subTest(claude=claude, codex=codex):
                pagina = montar.montar({**papel, "modelo": claude, "família no Codex": codex}, [], [])[0]
                self.assertIn(f"\nmodel: {claude}\neffort: {esforco}\n", pagina)

    def test_o_pesquisador_muda_de_modelo_da_camada_5_em_diante_e_a_pagina_o_mapa_e_o_arquivo_dizem_o_mesmo(self):
        import json
        agentes = montar.tabela(montar.MOTOR / "agentes.md")
        pares = json.loads((montar.MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))["modelos_por_camada"]
        self.assertEqual({"pesquisador": {"ate_a_4": {"model": "opus", "effort": "medium"}, "da_5_em_diante": {"model": "sonnet", "effort": "high"}}}, pares)
        for agente in agentes:
            with self.subTest(agente=agente["nome"]):
                pagina = (montar.MOTOR / "agentes" / f"{agente['nome']}.md").read_text(encoding="utf-8")
                self.assertEqual("(Sonnet, em esforço alto, da Camada 5 em diante) no Claude Code" in pagina, agente["nome"] == "pesquisador")
                if agente["nome"] == "pesquisador":
                    self.assertIn("\nmodel: opus\neffort: medium\n", pagina)
        outro = {**next(a for a in agentes if a["nome"] == "pesquisador"), "modelo": "fable", "família no Codex": "Astra"}  # o dono troca na tabela
        self.assertEqual({"model": "fable", "effort": "high"}, montar.modelos_por_camada([outro])["pesquisador"]["ate_a_4"])

    def test_declaracao_de_familias_recusa_nomes_versionados_ou_fora_do_plano(self):
        papel = montar.tabela(montar.MOTOR / "agentes.md")[0]
        for coluna, valor in (("modelo", "opus-5"), ("modelo", "haiku"),
                              ("família no Codex", "GPT-7-Sol"), ("família no Codex", "Lua")):
            with self.subTest(coluna=coluna, valor=valor), self.assertRaisesRegex(SystemExit, valor):
                montar.montar({**papel, coluna: valor}, [], [])

    def test_atualizar_modelos_separa_escolha_do_dono_da_automatica(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            produto = Path(t)
            catalogos = [{"Sol": "antigo-sol"}, {"Sol": "novo-sol"}, {}]
            with patch.object(instalar, "modelos_do_catalogo_codex", side_effect=catalogos):
                instalar.instalar_a_configuracao_do_codex(produto)
                front = produto / ".codex/agents/front.toml"
                form = produto / ".codex/agents/form.toml"
                front.write_text(front.read_text(encoding="utf-8").replace('model = "antigo-sol"', 'model = "escolha-local"'), encoding="utf-8")
                instalar.instalar_a_configuracao_do_codex(produto)
                self.assertEqual(tomllib.loads(front.read_text(encoding="utf-8"))["model"], "escolha-local")
                self.assertEqual(tomllib.loads(form.read_text(encoding="utf-8"))["model"], "novo-sol")
                instalar.instalar_a_configuracao_do_codex(produto)
                self.assertEqual(tomllib.loads(front.read_text(encoding="utf-8"))["model"], "escolha-local")
                self.assertNotIn("model", tomllib.loads(form.read_text(encoding="utf-8")))

    def test_lista_de_outro_codex_mantem_o_modelo_automatico_de_antes(self):
        # 13/12: a lista de modelos é uma só no computador e todo Codex dele a regrava; a de outra versão vem como None e não troca nada.
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            produto = Path(t)
            with patch.object(instalar, "modelos_do_catalogo_codex", side_effect=[{"Sol": "bom-sol"}, None]):
                instalar.instalar_a_configuracao_do_codex(produto)
                instalar.instalar_a_configuracao_do_codex(produto)
                texto = (produto / ".codex/agents/form.toml").read_text(encoding="utf-8")
                self.assertEqual(tomllib.loads(texto)["model"], "bom-sol")
                self.assertIn("# modelo automático do Delta-11: bom-sol", texto)
                self.assertNotIn("família ausente", texto)

    def test_conversa_retomada_confere_a_versao_pelo_codex_do_computador_e_nunca_fica_calada(self):
        # 14/12: a conversa nascida no Codex 0.175.0 e retomada depois de atualizar para o 0.177.4 guarda a versão velha na primeira linha;
        # na retomada, o `codex --version` vale de segunda testemunha quando bate com a lista; sem testemunha, o aviso diz o porquê e o conserto.
        from unittest.mock import patch
        spec = importlib.util.spec_from_file_location("codex_do_motor", AQUI.parent / "ganchos/motores/codex.py")
        codex = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(codex)
        modelos = [{"slug": s, "visibility": "list", "priority": n} for n, s in enumerate(("gpt-6.3-astra", "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6.2-terra"))]

        def montar_produto(t, versao_da_conversa):
            produto, casa = Path(t) / "produto", Path(t) / "casa"
            produto.mkdir()
            with patch.object(instalar, "modelos_do_catalogo_codex", return_value={"Astra": "gpt-6.2-astra", "Sol": "gpt-6.2-sol", "Terra": "gpt-6.2-terra"}):
                instalar.instalar_a_configuracao_do_codex(produto)
            (casa / ".codex").mkdir(parents=True)
            (casa / ".codex/models_cache.json").write_text(json.dumps({"client_version": "0.177.4", "models": modelos}), encoding="utf-8")
            conversa = Path(t) / "rollout-conversa.jsonl"
            if versao_da_conversa:
                conversa.write_text(json.dumps({"type": "session_meta", "payload": {"id": "x", "cli_version": versao_da_conversa}}) + "\n", encoding="utf-8")
            return produto, casa, str(conversa)

        def modelo_do_pixel(produto):
            return tomllib.loads((produto / ".codex/agents/pixel.toml").read_text(encoding="utf-8")).get("model")

        casos = [  # (versão na conversa, retomada, o que o computador diz, o PIXEL troca?, palavra do aviso)
            ("0.175.0", True, "0.177.4", True, ""),
            ("0.175.0", False, "0.177.4", False, "abra uma conversa nova"),
            ("0.175.0", True, "0.175.0", False, "o do computador diz 0.175.0"),
            ("0.177.4", False, "", True, ""),
            ("", True, "0.177.4", False, "não consegui saber qual versão"),
        ]
        for versao, retomada, instalado, troca, palavra in casos:
            with self.subTest(versao=versao, retomada=retomada, instalado=instalado), tempfile.TemporaryDirectory() as t:
                produto, casa, conversa = montar_produto(t, versao)
                with patch.object(codex, "versao_do_codex_instalado", return_value=instalado):
                    frases, aviso = codex.ajustar_modelos_dos_papeis(produto, casa, conversa, "", retomada=retomada)
                self.assertEqual(modelo_do_pixel(produto), "gpt-6.3-astra" if troca else "gpt-6.2-astra")
                self.assertEqual(any(f.startswith("pixel:") for f in frases), troca)
                if palavra:
                    self.assertIn(palavra, aviso)
                else:
                    self.assertEqual(aviso, "")

    def test_servidor_com_underscore_conserva_autorizacao_do_papel(self):
        mapa = montar.ferramentas_de_fora([
            {'nome': 'atlas', 'ferramentas': 'mcp__cua_repl__*'},
            {'nome': 'front', 'ferramentas': 'Read, Write'},
        ])
        # `claude-in-chrome` e `computer-use` entram vazios, de propósito (`ferramentas_de_fora`): são ferramentas do Claude Code que nenhum papel recebe.
        self.assertEqual(mapa['servidores'], {'cua_repl': ['atlas'], 'claude-in-chrome': [], 'computer-use': []})
        self.assertEqual(mapa['servidores']['cua_repl'], ['atlas'])

    def hooks_do_codex(self):
        return json.loads(montar.texto_do_hooks_do_codex())["hooks"]

    def test_so_a_trava_e_a_situacao_param_a_acao_quando_quebram(self):
        for nome, texto in (("texto gerado", montar.texto_do_hooks_do_codex()),
                            ("arquivo da porta de entrada", (montar.MOTOR / "porta-de-entrada/codex/hooks.json").read_text(encoding="utf-8"))):
            achados = montar.vigias_por_evento(json.loads(texto)["hooks"])
            with self.subTest(origem=nome):
                self.assertTrue(achados[("PreToolUse", "trava.py")])
                self.assertTrue(achados[("SessionStart", "situacao.py")])
                self.assertEqual({chave for chave, para in achados.items() if para}, {("PreToolUse", "trava.py"), ("SessionStart", "situacao.py")})
                for gancho in (g for grupos in json.loads(texto)["hooks"].values() for grupo in grupos for g in grupo["hooks"]):
                    self.assertIn(gancho.get("onFailure"), (None, "block"))

    def test_defeitos_do_delta_11_esta_na_abertura_no_pedido_e_no_fim_sem_prender_ninguem(self):
        hooks = self.hooks_do_codex()
        for evento in ("SessionStart", "UserPromptSubmit", "Stop"):
            comandos = [g["command"] for grupo in hooks[evento] for g in grupo["hooks"]]
            with self.subTest(evento=evento):
                self.assertEqual(1, sum("defeitos_do_delta_11.py" in c and c.endswith(" codex") for c in comandos), comandos)
        for evento in ("UserPromptSubmit", "Stop"):
            with self.subTest(evento=evento):
                self.assertTrue(all("matcher" not in grupo for grupo in hooks[evento]), hooks[evento])
        self.assertIn("matcher", hooks["SessionStart"][0])
        defeitos = [g for grupo in hooks["SessionStart"] for g in grupo["hooks"] if "defeitos_do_delta_11.py" in g["command"]]
        self.assertTrue(defeitos and all("onFailure" not in g for g in defeitos))
        self.assertTrue(montar.vigias_por_evento(hooks).keys() >= {("SessionStart", "defeitos_do_delta_11.py"), ("UserPromptSubmit", "defeitos_do_delta_11.py"), ("Stop", "defeitos_do_delta_11.py")})

    def test_as_duas_portas_ligam_os_mesmos_vigias_no_estado_de_hoje(self):
        self.assertEqual([], montar.diferencas_entre_as_portas(montar.texto_do_hooks_do_codex()))
        self.assertEqual([], montar.diferencas_entre_as_portas((montar.MOTOR / "porta-de-entrada/codex/hooks.json").read_text(encoding="utf-8")))

    def test_a_conferencia_das_portas_acusa_vigia_que_falta_ou_que_nao_para_na_falha(self):
        # Dados de mentira: a conferência lê o settings.json real, mas o texto do Codex é o que o teste monta; nada em disco muda.
        hooks = json.loads(montar.texto_do_hooks_do_codex())
        sem_defeitos_no_fim = json.loads(json.dumps(hooks))
        sem_defeitos_no_fim["hooks"]["Stop"] = []
        achado = montar.diferencas_entre_as_portas(json.dumps(sem_defeitos_no_fim))
        self.assertEqual(1, len(achado), achado)
        self.assertIn("defeitos_do_delta_11.py (Stop)", achado[0])
        self.assertIn("falta no Codex", achado[0])
        sem_a_trava = json.loads(json.dumps(hooks))
        del sem_a_trava["hooks"]["PreToolUse"]
        achado = montar.diferencas_entre_as_portas(json.dumps(sem_a_trava))
        self.assertTrue(any("trava.py (PreToolUse)" in linha and "falta no Codex" in linha for linha in achado), achado)
        trava_que_nao_para = json.loads(json.dumps(hooks))
        for grupo in trava_que_nao_para["hooks"]["PreToolUse"]:
            for gancho in grupo["hooks"]:
                gancho.pop("onFailure", None)
        achado = montar.diferencas_entre_as_portas(json.dumps(trava_que_nao_para))
        self.assertTrue(any("trava.py (PreToolUse)" in linha and "onFailure" in linha for linha in achado), achado)
        com_vigia_novo_no_claude = montar.MOTOR / "porta-de-entrada" / "settings.json"
        configuracao = json.loads(com_vigia_novo_no_claude.read_text(encoding="utf-8"))
        configuracao["hooks"].setdefault("PreCompact", []).append({"hooks": [{"type": "command", "command": "python3 .claude/hooks/delta-11/vigia-novo.py"}]})
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            falso = Path(t)
            (falso / "porta-de-entrada").mkdir()
            (falso / "porta-de-entrada" / "settings.json").write_text(json.dumps(configuracao), encoding="utf-8")
            with patch.object(montar, "MOTOR", falso):
                achado = montar.diferencas_entre_as_portas(montar.texto_do_hooks_do_codex())
        self.assertEqual(1, len(achado), achado)
        self.assertIn("vigia-novo.py (PreCompact)", achado[0])

    def test_o_terminal_nao_grava_em_agents_e_o_config_gerado_nao_tem_max_depth(self):
        self.assertIn(".agents", montar.NAO_GRAVA_PELO_TERMINAL)
        self.assertIn(".codex", montar.NAO_GRAVA_PELO_TERMINAL)
        agentes = montar.tabela(montar.MOTOR / "agentes.md")
        atlas = next(a for a in agentes if a["nome"] == "atlas")
        texto = montar.texto_do_config_do_codex(atlas, montar.ler_lugares(agentes), montar.ler_rotas(agentes))
        self.assertNotIn("max_depth", texto)
        dados = tomllib.loads(texto)
        self.assertNotIn("max_depth", dados["agents"])
        self.assertEqual(6, dados["agents"]["max_concurrent_threads_per_session"])
        self.assertNotIn("max_depth", (montar.MOTOR / "porta-de-entrada/codex/config.toml").read_text(encoding="utf-8"))
        lugares = json.loads((montar.MOTOR / "agentes/lugares.json").read_text(encoding="utf-8"))
        self.assertIn(".agents", lugares["lugares_que_o_terminal_nao_grava"])

    def test_instrucoes_pessoais_do_codex_valem_so_para_o_atlas(self):
        """13/12: o Codex junta o `AGENTS.md` da casa dele a toda conversa; cada agente chamado é avisado de que ali só vale a página dele, o ATLAS não
        (no Claude Code, o ATLAS lê as instruções pessoais e o agente chamado nasce sem elas). O instalador avisa o dono quando o arquivo existe."""
        agentes = montar.tabela(montar.MOTOR / "agentes.md")
        lugares, rotas = montar.ler_lugares(agentes), montar.ler_rotas(agentes)
        atlas = next(a for a in agentes if a["nome"] == "atlas")
        frase = "as instruções pessoais do dono"
        self.assertNotIn(frase, tomllib.loads(montar.texto_do_config_do_codex(atlas, lugares, rotas))["developer_instructions"])
        for agente in agentes:
            if agente["nome"] != "atlas":
                self.assertIn(frase, tomllib.loads(montar.texto_do_agente_do_codex(agente, lugares, rotas))["developer_instructions"], agente["nome"])
        with tempfile.TemporaryDirectory() as t:
            casa = Path(t)
            original = instalar.carimbo_do_motor
            instalar.carimbo_do_motor = lambda: type("Carimbo", (), {"casa": staticmethod(lambda: casa)})
            try:
                self.assertEqual([], instalar.instrucoes_pessoais_do_codex())
                (casa / ".codex").mkdir()
                (casa / ".codex/AGENTS.md").write_text("", encoding="utf-8")
                self.assertEqual([], instalar.instrucoes_pessoais_do_codex(), "o arquivo vazio não pesa")
                (casa / ".codex/AGENTS.md").write_text("Responda curto.\n", encoding="utf-8")
                self.assertEqual([(casa / ".codex/AGENTS.md").as_posix()], instalar.instrucoes_pessoais_do_codex())
                (casa / ".codex/AGENTS.override.md").write_text("Outro.\n", encoding="utf-8")
                self.assertEqual([(casa / ".codex/AGENTS.override.md").as_posix()], instalar.instrucoes_pessoais_do_codex(), "o override é o que o Codex lê")
                instalar.avisos.clear()
                instalar.avisar_do_codex(casa, True)
                self.assertTrue(any("AGENTS.override.md" in a and "cada agente do Delta-11" in a for a in instalar.avisos), instalar.avisos)
            finally:
                instalar.carimbo_do_motor = original
                instalar.avisos.clear()

    def test_atualizar_nao_apaga_hook_do_dono_no_mesmo_grupo(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            (p / '.codex').mkdir()
            proprio = {'type': 'command', 'command': 'python3 meu-vigia.py'}
            antigo = {'type': 'command', 'command': 'python3 "' + t + '/.claude/hooks/delta-11/trava.py" codex'}
            (p / '.codex/hooks.json').write_text(json.dumps({'hooks': {'PreToolUse': [
                {'matcher': 'Bash', 'hooks': [antigo, proprio]},
            ]}}), encoding="utf-8")
            instalar.instalar_a_configuracao_do_codex(p)
            grupos = json.loads((p / '.codex/hooks.json').read_text(encoding="utf-8"))['hooks']['PreToolUse']
            self.assertIn({'matcher': 'Bash', 'hooks': [proprio]}, grupos)
            instalar.instalar_a_configuracao_do_codex(p)
            self.assertEqual(grupos, json.loads((p / '.codex/hooks.json').read_text(encoding="utf-8"))['hooks']['PreToolUse'])

    def test_atualizar_conserva_config_pessoal_apos_bloco_gerado(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            instalar.instalar_a_configuracao_do_codex(p)
            config = p / '.codex/config.toml'
            with config.open('a', encoding="utf-8") as f:
                f.write('\n[mcp_servers.meu_servidor]\ncommand = "meu-programa"\n')
            instalar.instalar_a_configuracao_do_codex(p)
            self.assertEqual(tomllib.loads(config.read_text(encoding="utf-8"))['mcp_servers']['meu_servidor']['command'], 'meu-programa')
            instalar.instalar_a_configuracao_do_codex(p)
            self.assertEqual(tomllib.loads(config.read_text(encoding="utf-8"))['mcp_servers']['meu_servidor']['command'], 'meu-programa')

    def test_atualizar_conserva_texto_pessoal_multilinha_exatamente(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            instalar.instalar_a_configuracao_do_codex(p)
            config = p / '.codex/config.toml'
            texto = 'primeira linha\nsegunda linha'
            with config.open('a', encoding="utf-8") as f:
                f.write('\n[mcp_servers.meu_servidor.env]\nNOTA = ' + json.dumps(texto) + '\n')
            for _ in range(2):
                instalar.instalar_a_configuracao_do_codex(p)
                self.assertEqual(tomllib.loads(config.read_text(encoding="utf-8"))['mcp_servers']['meu_servidor']['env']['NOTA'], texto)


if __name__ == '__main__':
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    unittest.main()
