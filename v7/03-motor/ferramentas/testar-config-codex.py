#!/usr/bin/env python3
"""Regressões de geração e atualização da porta Codex; só pastas descartáveis."""
import os
import sys
import importlib.util
import json
import tempfile
import tomllib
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


class ConfigCodex(unittest.TestCase):
    def test_esforco_segue_a_familia_do_codex_independentemente_do_claude(self):
        papel = montar.tabela(montar.MOTOR / "agentes.md")[0]
        for claude in ("fable", "opus", "sonnet"):
            for codex, esforco in (("Astra", "high"), ("Sol", "medium"), ("Terra", "medium")):
                with self.subTest(claude=claude, codex=codex):
                    agente = {**papel, "modelo": claude, "família no Codex": codex}
                    dados = tomllib.loads(montar.texto_do_agente_do_codex(agente, [], []))
                    self.assertEqual(esforco, dados["model_reasoning_effort"])
                    self.assertIn(f"{claude.capitalize()} no Claude Code e {codex} no Codex", dados["developer_instructions"])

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
                front.write_text(front.read_text().replace('model = "antigo-sol"', 'model = "escolha-local"'))
                instalar.instalar_a_configuracao_do_codex(produto)
                self.assertEqual(tomllib.loads(front.read_text())["model"], "escolha-local")
                self.assertEqual(tomllib.loads(form.read_text())["model"], "novo-sol")
                instalar.instalar_a_configuracao_do_codex(produto)
                self.assertEqual(tomllib.loads(front.read_text())["model"], "escolha-local")
                self.assertNotIn("model", tomllib.loads(form.read_text()))

    def test_servidor_com_underscore_conserva_autorizacao_do_papel(self):
        mapa = montar.ferramentas_de_fora([
            {'nome': 'atlas', 'ferramentas': 'mcp__cua_repl__*'},
            {'nome': 'front', 'ferramentas': 'Read, Write'},
        ])
        self.assertEqual(mapa['servidores'], {'cua_repl': ['atlas']})

    def test_atualizar_nao_apaga_hook_do_dono_no_mesmo_grupo(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            (p / '.codex').mkdir()
            proprio = {'type': 'command', 'command': 'python3 meu-vigia.py'}
            antigo = {'type': 'command', 'command': 'python3 "' + t + '/.claude/hooks/delta-11/trava.py" codex'}
            (p / '.codex/hooks.json').write_text(json.dumps({'hooks': {'PreToolUse': [
                {'matcher': 'Bash', 'hooks': [antigo, proprio]},
            ]}}))
            instalar.instalar_a_configuracao_do_codex(p)
            grupos = json.loads((p / '.codex/hooks.json').read_text())['hooks']['PreToolUse']
            self.assertIn({'matcher': 'Bash', 'hooks': [proprio]}, grupos)
            instalar.instalar_a_configuracao_do_codex(p)
            self.assertEqual(grupos, json.loads((p / '.codex/hooks.json').read_text())['hooks']['PreToolUse'])

    def test_atualizar_conserva_config_pessoal_apos_bloco_gerado(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            instalar.instalar_a_configuracao_do_codex(p)
            config = p / '.codex/config.toml'
            with config.open('a') as f:
                f.write('\n[mcp_servers.meu_servidor]\ncommand = "meu-programa"\n')
            instalar.instalar_a_configuracao_do_codex(p)
            self.assertEqual(tomllib.loads(config.read_text())['mcp_servers']['meu_servidor']['command'], 'meu-programa')
            instalar.instalar_a_configuracao_do_codex(p)
            self.assertEqual(tomllib.loads(config.read_text())['mcp_servers']['meu_servidor']['command'], 'meu-programa')

    def test_atualizar_conserva_texto_pessoal_multilinha_exatamente(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            instalar.instalar_a_configuracao_do_codex(p)
            config = p / '.codex/config.toml'
            texto = 'primeira linha\nsegunda linha'
            with config.open('a') as f:
                f.write('\n[mcp_servers.meu_servidor.env]\nNOTA = ' + json.dumps(texto) + '\n')
            for _ in range(2):
                instalar.instalar_a_configuracao_do_codex(p)
                self.assertEqual(tomllib.loads(config.read_text())['mcp_servers']['meu_servidor']['env']['NOTA'], texto)


if __name__ == '__main__':
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    unittest.main()
