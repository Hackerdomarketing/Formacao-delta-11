#!/usr/bin/env python3
"""Regressões de geração e atualização da porta Codex; só pastas descartáveis."""
import importlib.util
import json
import tempfile
import tomllib
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def carregar(nome):
    spec = importlib.util.spec_from_file_location(nome.replace('-', '_'), AQUI / (nome + '.py'))
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


montar = carregar('montar-agentes')
instalar = carregar('instalar')


class ConfigCodex(unittest.TestCase):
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
    unittest.main()
