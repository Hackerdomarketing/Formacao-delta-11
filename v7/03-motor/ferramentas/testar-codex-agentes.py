#!/usr/bin/env python3
"""Regressões do ciclo Codex: eventos sintéticos, registros em pasta temporária, nenhum agente externo."""
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

GANCHOS = Path(__file__).resolve().parent.parent / "ganchos"
sys.path.insert(0, str(GANCHOS))
import motor
import registro_de_cronos as reg
import trava

codex = motor.tradutor_de("codex")
spec = importlib.util.spec_from_file_location("cronos_vivo", GANCHOS / "cronos-vivo.py")
cronos_vivo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cronos_vivo)


def evento(nome, dados, depois=False, resposta=None, **mais):
    if "spawn_agent" in str(nome) and isinstance(dados, dict):
        dados = {"fork_turns": "none", **dados}  # o jeito certo de chamar no Codex (a lei Carga)
    bruto = {"hook_event_name": "PostToolUse" if depois else "PreToolUse", "session_id": "pai-1",
             "tool_name": nome, "tool_input": dados, "tool_use_id": "call-1", "cwd": "/produto", **mais}
    if depois:
        bruto["tool_response"] = resposta
    return motor.traduzir(bruto, "codex")


class CicloCodex(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        self.pasta = self.raiz / "vivos"
        self.pasta.mkdir()
        for nome, valor in (("PASTA", self.pasta), ("SONO", self.pasta / "sono/historico.json"),
                            ("TRABALHO", self.pasta / "trabalho"), ("ARQUITETOS", self.pasta / "arquitetos")):
            p = patch.object(reg, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        for alvo, nome, valor in ((motor, "PROGRAMA_DITO", "codex"), (reg, "processo_da_conversa", lambda: 123),
                                  (reg, "mapa", lambda: {"silencio_max_minutos": 30, "cronos_nascer_max_segundos": 60}),
                                  (reg, "esteiras_rodando", lambda *a: []),
                                  (codex, "pasta_das_conversas", lambda: self.raiz / "sessions")):
            p = patch.object(alvo, nome, valor)
            p.start()
            self.addCleanup(p.stop)

    def chamada(self, **mais):
        return evento("collaboration.spawn_agent", {"task_name": "cronos_c2", "agent_type": "cronos",
                      "message": "Conduza .delta-11/quadro/camada-2/"}, **mais)

    def iniciar(self):
        antes = self.chamada()
        reg.anotar_pedido("camada-2", "pai-1", "cronos_c2")
        codex.liberar(antes, self.raiz)
        reg.registrar_resultado_codex(self.chamada(depois=True, resposta={"task_name": "/root/cronos_c2"}))
        return reg.registros()[0]

    def test_alias_nao_escapa_da_rota_de_agentes(self):
        for prefixo in ("", "collaboration", "collaboration.", "functions."):
            with self.subTest(prefixo=prefixo):
                self.assertEqual(evento(prefixo + "spawn_agent", {"agent_type": "cronos"})["ferramenta"], "Agent")
                self.assertEqual(evento(prefixo + "followup_task", {"target": "/root/c"})["ferramenta"], "SendMessage")
                self.assertEqual(evento(prefixo + "interrupt_agent", {"target": "/root/c"})["ferramenta"], "TaskStop")

    def test_lei_carga_na_chamada_de_agente(self):
        bruto = lambda nome, dados, hook="PreToolUse": motor.traduzir({"hook_event_name": hook, "session_id": "pai-1", "tool_name": nome,
                                                                       "tool_input": dados, "tool_use_id": "c", "cwd": "/produto"}, "codex")
        self.assertEqual(bruto("multi_agent_v1spawn_agent", {"agent_type": "front", "fork_turns": "none"})["ferramenta"], "Agent")
        with self.assertRaisesRegex(codex.PedidoInvalido, "fork_turns"):
            bruto("multi_agent_v1spawn_agent", {"agent_type": "front"})
        with self.assertRaisesRegex(codex.PedidoInvalido, "não confere"):
            bruto("spawn_agents_on_csv", {"csv": "x"})
        with self.assertRaisesRegex(codex.PedidoInvalido, "fork_turns"):
            bruto("spawn_agent", {"agent_type": "front", "fork_turns": "none", "fork_context": True})
        self.assertEqual(bruto("spawn_agent", {"agent_type": "front", "fork_context": False})["ferramenta"], "Agent")
        self.assertEqual(bruto("spawn_agent", {"agent_type": "front"}, "PostToolUse")["ferramenta_original"], "spawn_agent")
        self.assertEqual(bruto("mcp__outro__spawn_agent", {})["ferramenta_original"], "mcp__outro__spawn_agent")

    def test_eventos_reais_0172_com_namespace_concatenado(self):
        # Forma integral capturada por DELTA11_CAPTURAR_EVENTOS em 25/11/2026,
        # sessão --no-daemon 0.172.0. Somente identificadores, caminhos e mensagem foram sanitizados.
        bruto = {"session_id": "pai-1", "turn_id": "turno-1", "transcript_path": "/sandbox/rollout-pai.jsonl",
            "cwd": str(self.raiz), "hook_event_name": "PreToolUse", "model": "modelo-do-pulso", "permission_mode": "default",
            "tool_name": "collaborationspawn_agent", "tool_input": {"agent_type": "cronos", "task_name": "cronos_c2",
                "message": "Conduza .delta-11/quadro/camada-2/"}, "tool_use_id": "call-capturado"}
        with self.assertRaisesRegex(codex.PedidoInvalido, "fork_turns"):  # o evento capturado, como veio: sem fork_turns, o Codex copiaria a conversa (lei Carga)
            motor.traduzir(bruto, "codex")
        bruto["tool_input"]["fork_turns"] = "none"  # o jeito certo, desde 28/11
        antes = motor.traduzir(bruto, "codex")
        self.assertEqual(antes["ferramenta"], "Agent")
        reg.anotar_pedido("camada-2", "pai-1", "cronos_c2")
        codex.liberar(antes, self.raiz)
        depois = motor.traduzir({**bruto, "hook_event_name": "PostToolUse",
            "tool_response": '{"task_name":"/root/cronos_c2"}'}, "codex")
        reg.registrar_resultado_codex(depois)
        arquivo = self.transcricao()
        # Na captura, Post de spawn veio ANTES de SubagentStart.
        self.gancho("SubagentStart")
        self.assertEqual(len(reg.registros()), 1)
        self.assertEqual(reg.registros()[0]["agente"], "filho-1")
        self.assertTrue(reg.registros()[0]["trabalhando"])
        self.gancho("SubagentStop", agent_transcript_path=str(arquivo))
        self.assertFalse(reg.registros()[0]["trabalhando"])

    def test_alias_concat_nao_remove_prefixo_de_outra_ferramenta(self):
        self.assertEqual(codex.nome_da_ferramenta("mcp__collaborationspawn_agent"), "mcp__collaborationspawn_agent")
        self.assertEqual(codex.nome_da_ferramenta("collaborationspawn_agent_extra"), "collaborationspawn_agent_extra")

    def test_mensagem_cifrada_real_sem_quadro_recusa_fechado(self):
        # O hook 0.172 recebe message cifrada na V2; o tradutor não pode inventar o quadro por task_name.
        pedido = evento("collaborationspawn_agent", {"agent_type": "cronos", "task_name": "cronos_camada_2",
            "message": "gAAAAAB-mensagem-cifrada-sanitizada"})
        with self.assertRaises(trava.Recusa):
            trava.conferir_um_cronos(pedido["dados"], pedido)
        self.assertEqual(reg.registros(), [])

    def declaracao(self, mensagem="gAAAAAB-cifrado-sanitizado", tarefa="quadro_camada_2__retomada", **mais):
        with patch.object(codex, "raiz_do_produto", return_value=self.raiz):
            return evento("collaborationspawn_agent", {"agent_type": "cronos", "task_name": tarefa, "message": mensagem}, cwd=str(self.raiz), **mais)

    def conferir_na_trava(self, pedido):
        # Mapa real gerado do Delta-11; só redireciona o produto e os registros ao temporário do teste.
        with patch.object(trava, "AQUI", GANCHOS.parent / "agentes"), patch.object(motor, "raiz", return_value=self.raiz):
            return trava.conferir(pedido, self.raiz)

    def criar_quadro(self, nome="camada-2", situacao="aberto"):
        pasta = self.raiz / ".delta-11/quadro" / nome
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "quadro.md").write_text("Situação: " + situacao + "\n", encoding="utf-8")
        return pasta

    def test_retomada_avisa_se_quadro_diz_selada_sem_decisao_do_selador(self):
        pasta = self.criar_quadro(situacao="selada")
        with patch.object(reg, "esteiras_rodando", return_value=[]):
            for selo in (None, "Decisão: BLOQUEADO", "Decisão: SELADO | BLOQUEADO"):
                if selo:
                    (pasta / "selo.md").write_text(selo, encoding="utf-8")
                with self.subTest(selo=selo):
                    self.assertTrue(any("Selador" in aviso for aviso in reg.parados_no_meio(self.raiz)))

    def test_retomada_confere_prova_em_cada_linha_do_selo(self):
        pasta = self.criar_quadro(situacao="selada")
        cabecalho = "Decisão: SELADO\n| Critério | Prova | Cumprido |\n|---|---|---|\n"
        linha = "| Cadastro | Teste de cadastro passou | sim |\n"
        with patch.object(reg, "esteiras_rodando", return_value=[]):
            casos = [
                ("", True),
                (linha + "| Login | | sim |", True),
                (linha + "| Login | Teste falhou | não cumprido |", True),
                (linha + "| Login | Falta executar | pendente |", True),
                (linha, False),
            ]
            for linhas, espera_aviso in casos:
                (pasta / "selo.md").write_text(cabecalho + linhas, encoding="utf-8")
                with self.subTest(linhas=linhas):
                    self.assertEqual(bool(reg.parados_no_meio(self.raiz)), espera_aviso)

    def test_abertura_com_recado_livre_chega_ao_cronos(self):
        pasta = self.criar_quadro()
        (pasta / "abertura.md").write_text("Construir a estrutura prevista na Luz.\n", encoding="utf-8")
        pedido = self.declaracao(mensagem="A abertura está pronta em .delta-11/quadro/camada-2/. Pode começar.")
        self.assertIsNone(self.conferir_na_trava(pedido))
        self.assertTrue(reg.quadro_aberto(self.raiz, "camada-2"))

    def test_contrato_de_tarefa_declara_quadro_sem_fabricar_prompt(self):
        self.criar_quadro()
        pedido = self.declaracao()
        self.assertEqual(pedido["dados"].get("quadro_declarado"), "camada-2")
        self.assertEqual(pedido["dados"].get("quadro_declarado_origem"), "task_name")
        self.assertEqual(pedido["dados"]["prompt"], "gAAAAAB-cifrado-sanitizado")

    def test_contrato_desconhecido_ambiguo_ou_invalido_recusa(self):
        self.criar_quadro()
        for tarefa in ("quadro_desconhecido__x", "quadro_camada_2__", "quadro_../camada_2__x", "quadro_camada_2___x"):
            with self.subTest(tarefa=tarefa), self.assertRaises(codex.PedidoInvalido):
                self.declaracao(tarefa=tarefa)
        self.criar_quadro("Camada-2")
        # No Mac padrão o disco reúne nomes que diferem só em maiúsculas. Simula apenas o inventário
        # de um disco sensível a maiúsculas; o resolvedor e as verificações dos diretórios são reais.
        base = self.raiz / ".delta-11/quadro"
        with patch.object(Path, "iterdir", return_value=iter([base / "camada-2", base / "Camada-2"])):
            with self.assertRaises(codex.PedidoInvalido):
                self.declaracao()

    def test_contrato_nao_aceita_symlink_de_quadro_ou_da_pasta(self):
        quadro = self.criar_quadro()
        (quadro.parent / "atalho").symlink_to(quadro, target_is_directory=True)
        with self.assertRaises(codex.PedidoInvalido):
            self.declaracao(tarefa="quadro_atalho__x")
        # Também rejeita uma árvore quadro inteira redirecionada, sem ler o destino como se fosse o produto.
        quadro.parent.rename(quadro.parent.with_name("quadro-real"))
        quadro.parent.symlink_to(quadro.parent.with_name("quadro-real"), target_is_directory=True)
        with self.assertRaises(codex.PedidoInvalido):
            self.declaracao()

    def test_nome_real_maiusculo_nao_escapa_medicao_nem_rota_de_pedido(self):
        # Não cria antes o nome minúsculo: no APFS padrão isso conservaria a grafia anterior.
        self.criar_quadro("Camada-7", "esperando o tempo até 2999-12-31 23:59")
        with self.assertRaisesRegex(codex.PedidoInvalido, "minúsculas"):
            self.declaracao(tarefa="quadro_camada_7__retomada")
        self.criar_quadro("Pedido-1")
        self.criar_quadro("camada-2")
        with self.assertRaisesRegex(codex.PedidoInvalido, "minúsculas"):
            self.declaracao(tarefa="quadro_pedido_1__retomada")
        self.assertEqual(reg.registros(), [])

    def test_post_cifrado_registra_quadro_declarado_e_stop_tagged_completed(self):
        self.criar_quadro()
        antes = self.declaracao()
        self.assertIsNone(self.conferir_na_trava(antes))
        codex.liberar(antes, self.raiz)
        depois = self.declaracao(depois=True, resposta='{"task_name":"/root/quadro_camada_2__retomada"}')
        reg.registrar_resultado_codex(depois)
        self.assertEqual(len(reg.registros()), 1)
        self.assertEqual(reg.registros()[0]["quadro"], "camada-2")
        args = {"target": "/root/quadro_camada_2__retomada"}
        codex.liberar(evento("collaborationinterrupt_agent", args, tool_use_id="parar-tagged"), self.raiz)
        reg.registrar_resultado_codex(evento("collaborationinterrupt_agent", args, depois=True, tool_use_id="parar-tagged",
            resposta='{"previous_status":{"completed":"Final sanitizado"}}'))
        self.assertFalse(reg.registros()[0]["trabalhando"])

    def test_trava_compara_todos_os_quadros_legiveis_ao_declarado(self):
        self.criar_quadro()
        pedido = self.declaracao(mensagem="Conduza .delta-11/quadro/camada-2/ e .delta-11/quadro/camada-3/")
        self.assertIn("diverge", self.conferir_na_trava(pedido))
        self.assertEqual(reg.registros(), [])

    def test_reabertura_decidida_durante_medicao_nas_duas_portas(self):
        prazo = "2999-12-31 23:59"
        origem = self.criar_quadro("camada-7", "esperando o tempo até " + prazo)
        destino = "camada-3-r1"
        linhas = origem.parent / destino / "linhas"
        linhas.mkdir(parents=True)
        for porta in ("claude-code", "codex"):
            for tamanho, papel in (("pequeno", "cronos"), ("médio", "cronos"), ("grande", "arquiteto")):
                with self.subTest(porta=porta, tamanho=tamanho):
                    (origem / "abertura.md").write_text("Tamanho: " + tamanho, encoding="utf-8")
                    referencia = f".delta-11/quadro/{destino}/linhas/{papel}-1.md"
                    mensagem = referencia if porta == "codex" else f"[Conduza a camada reaberta]({referencia})"
                    if porta == "codex":
                        pedido = self.declaracao(mensagem, "quadro_camada_3_r1__reaberta")
                    else:
                        pedido = motor.traduzir({"agent_type": "atlas", "session_id": "pai-1",
                            "hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": {
                                "subagent_type": "cronos", "prompt": mensagem, "run_in_background": True}}, porta)
                    # A existência da pasta ou a decisão escrita pelo papel errado não autoriza.
                    prova = f"Reabertura: camada-7 -> {destino}\nMedição até: {prazo}\n"
                    outro = "cronos" if papel == "arquiteto" else "arquiteto"
                    (linhas / f"{outro}-1.md").write_text(prova, encoding="utf-8")
                    certa = linhas / f"{papel}-1.md"
                    for invalida in ("", prova.replace("camada-7", "camada-7-r1"),
                                     prova.replace(destino, "camada-4-r1"), prova.replace("2999", "2998")):
                        certa.write_text(invalida, encoding="utf-8")
                        self.assertIn("mede o produto", self.conferir_na_trava(pedido))
                    certa.write_text(prova, encoding="utf-8")
                    with patch.object(reg, "anotar_pedido"):
                        self.assertIsNone(self.conferir_na_trava(pedido))

    def test_compatibilidade_da_decisao_e_retomada(self):
        prazo = "2999-12-31 23:59"
        origem = self.criar_quadro("camada-7", "esperando o tempo até " + prazo)
        destino = "camada-3-r1"
        pasta = self.criar_quadro(destino)
        linhas = pasta / "linhas"
        linhas.mkdir()
        referencia = f".delta-11/quadro/{destino}/linhas/cronos-1.md"
        (self.raiz / referencia).write_text(f"Reabertura: camada-7 -> {destino}\nMedição até: {prazo}\n", encoding="utf-8")
        (pasta / "selo.md").write_text("**Decisão:** BLOQUEADO", encoding="utf-8")
        reg.gravar("filho.json", {"agente": "filho", "sessao": "pai-1", "quadro": destino, "trabalhando": False})
        for abertura in ("Tamanho: **pequeno** (nenhum sinal).", "**Caminho:** médio (dois sinais).",
                         "Pelos sinais, o produto é pequeno."):
            (origem / "abertura.md").write_text(abertura, encoding="utf-8")
            for porta in ("codex", "claude-code"):
                for msg, permite in ((referencia, True), (f"[Retome conforme a decisão]({referencia})", True),
                                     ("Pedido comum: troque o botão", False), ("Troque o botão\n" + referencia, False)):
                    with self.subTest(abertura=abertura, porta=porta, mensagem=msg):
                        nome = "followup_task" if porta == "codex" else "SendMessage"
                        dados = {"target" if porta == "codex" else "to": "filho", "message": msg}
                        ev = motor.traduzir({"agent_type": "atlas", "session_id": "pai-1", "hook_event_name": "PreToolUse",
                                             "tool_name": nome, "tool_input": dados}, porta)
                        self.assertEqual(self.conferir_na_trava(ev) is None, permite)
        for abertura in ("", "Tamanho: pequeno\nCaminho: grande", "Tamanho: pequeno ou grande"):
            (origem / "abertura.md").write_text(abertura, encoding="utf-8")
            self.assertFalse(trava.reabertura_decidida(self.raiz.resolve(), "camada-7", destino, prazo, referencia, ""))
        (origem / "abertura.md").write_text("Tamanho: pequeno", encoding="utf-8")
        for alvo in ("camada-7-r1", "camada-4-7-r1", "camada-3-4-r1", "camada-1-2-r1"):
            ref_alvo = f".delta-11/quadro/{alvo}/linhas/cronos-1.md"
            arquivo = self.raiz / ref_alvo
            arquivo.parent.mkdir(parents=True)
            arquivo.write_text(f"Reabertura: camada-7 -> {alvo}\nMedição até: {prazo}\n", encoding="utf-8")
            with self.subTest(alvo=alvo):
                self.assertFalse(trava.reabertura_decidida(self.raiz.resolve(), "camada-7", alvo, prazo, ref_alvo, ""))
        for sufixo, esperado in (("retomada", False), ("reabertura", True)):
            pedido = self.declaracao(tarefa="quadro_camada_3_r1__" + sufixo)
            with patch.object(reg, "anotar_pedido"):
                self.assertEqual(self.conferir_na_trava(pedido) is None, esperado)
        (pasta / "selo.md").write_text("Decisão: SELADO", encoding="utf-8")
        self.assertFalse(trava.reabertura_decidida(self.raiz.resolve(), "camada-7", destino, prazo, referencia, ""))

    def preparar_reabertura_da_issue(self, tamanho="grande", decisor="arquiteto"):
        """O cenário das issues #2 e #4: a Camada 1 e a 1-r1 seladas, a origem 5-r1 aberta e a decisão na linha de quem decide."""
        for nome in ("camada-1", "camada-1-r1"):
            (self.criar_quadro(nome, "selada") / "selo.md").write_text("Decisão: SELADO\n", encoding="utf-8")
        origem = self.criar_quadro("camada-5-r1", "trabalhando")
        (origem / "abertura.md").write_text("Tamanho: " + tamanho + "\n", encoding="utf-8")
        (origem / "linhas").mkdir()
        decisao = origem / "linhas" / f"{decisor}-8.md"
        decisao.write_text("Parecer sobre a lista de funções.\n\nReabertura: camada-5-r1 -> camada-1-r2\n", encoding="utf-8")
        return origem, decisao

    def test_reabertura_fora_da_medicao_parte_sem_a_pasta_do_destino(self):
        # Issues #2 e #4: o ATLAS chama o CRONOS da reaberta antes de a pasta existir; ela nasce com ele.
        self.preparar_reabertura_da_issue()
        destino = self.raiz / ".delta-11/quadro/camada-1-r2"
        antes = self.declaracao(tarefa="quadro_camada_1_r2__reabertura")
        self.assertEqual(antes["dados"]["quadro_declarado"], "camada-1-r2")
        self.assertIsNone(self.conferir_na_trava(antes))
        self.assertFalse(destino.exists())  # o motor não cria a pasta: quem a cria é o CRONOS dela
        # Chamada repetida para o mesmo destino: um só CRONOS.
        self.assertIn("um por vez", self.conferir_na_trava(self.declaracao(tarefa="quadro_camada_1_r2__reabertura")))
        codex.liberar(antes, self.raiz)
        reg.registrar_resultado_codex(self.declaracao(tarefa="quadro_camada_1_r2__reabertura", depois=True,
                                                      resposta='{"task_name":"/root/quadro_camada_1_r2__reabertura"}'))
        self.assertEqual([r["quadro"] for r in reg.registros()], ["camada-1-r2"])

    def test_reabertura_sem_pasta_continua_barrada_sem_a_decisao_certa(self):
        def recusa(tarefa="quadro_camada_1_r2__reabertura"):
            with patch.object(reg, "anotar_pedido"):
                return self.conferir_na_trava(self.declaracao(tarefa=tarefa))
        origem, decisao = self.preparar_reabertura_da_issue()
        texto = decisao.read_text(encoding="utf-8")
        self.assertIsNone(recusa())
        casos = (
            ("sem decisão", lambda: decisao.write_text("Parecer sem decisão.\n", encoding="utf-8")),
            ("destino divergente", lambda: decisao.write_text(texto.replace("camada-1-r2", "camada-1-r3"), encoding="utf-8")),
            ("origem que não é a pasta da linha", lambda: decisao.write_text(texto.replace("camada-5-r1 ->", "camada-4 ->"), encoding="utf-8")),
            ("decisor errado para o tamanho", lambda: decisao.rename(decisao.with_name("cronos-8.md"))),
            ("origem já selada com outro quadro aberto", lambda: ((origem / "quadro.md").write_text("Situação: selada\n", encoding="utf-8"),
                                                                 self.criar_quadro("pedido-z", "trabalhando"))),
            ("última revisão ainda aberta", lambda: (origem.parent / "camada-1-r1" / "selo.md").write_text("Decisão: BLOQUEADO\n", encoding="utf-8")),
        )
        for nome, estragar in casos:
            with self.subTest(caso=nome):
                estragar()
                self.assertIn("ainda não existe", recusa())
            # volta ao cenário que vale antes do próximo caso
            for arquivo in decisao.parent.glob("*.md"):
                arquivo.unlink()
            decisao.write_text(texto, encoding="utf-8")
            (origem / "quadro.md").write_text("Situação: trabalhando\n", encoding="utf-8")
            (origem.parent / "camada-1-r1" / "selo.md").write_text("Decisão: SELADO\n", encoding="utf-8")
            if (origem.parent / "pedido-z").is_dir():
                self.criar_quadro("pedido-z", "feita")
            self.assertIsNone(recusa())
        # Destino que não é a próxima revisão livre, mesmo com a decisão apontando para ele.
        decisao.write_text(texto.replace("camada-1-r2", "camada-1-r3"), encoding="utf-8")
        self.assertIn("ainda não existe", recusa("quadro_camada_1_r3__reabertura"))
        decisao.write_text(texto, encoding="utf-8")
        # A pasta que junta camadas não se reabre, nem selada e com a decisão certa: cada camada se reabre pelo nome dela.
        (self.criar_quadro("camada-1-2", "selada") / "selo.md").write_text("Decisão: SELADO\n", encoding="utf-8")
        decisao.write_text(texto.replace("camada-1-r2", "camada-1-2-r1"), encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-1-2-r1"), "")
        decisao.write_text(texto, encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-1-r2"), "camada-5-r1")
        # Duas origens decidindo o mesmo destino: sem vínculo único, não parte.
        outra = self.criar_quadro("pedido-1", "trabalhando")
        (outra / "abertura.md").write_text("Tamanho: grande\n", encoding="utf-8")
        (outra / "linhas").mkdir()
        (outra / "linhas" / "arquiteto-1.md").write_text("Reabertura: pedido-1 -> camada-1-r2\n", encoding="utf-8")
        self.assertIn("ainda não existe", recusa())
        # Só o nome de reabertura dispensa a pasta; os outros continuam exigindo que ela exista.
        for tarefa in ("quadro_camada_1_r2__retomada", "quadro_camada_7_r1__reabertura", "quadro_camada_2__reabertura"):
            with self.subTest(tarefa=tarefa), self.assertRaises(codex.PedidoInvalido):
                self.declaracao(tarefa=tarefa)

    def test_reabertura_com_tudo_selado_parte_da_reaberta_que_acabou_de_selar(self):
        # A1: CRONOS.md manda retestar as de cima já seladas e reabrir a que falhar; com tudo selado, a decisão está na que selou.
        origem, decisao = self.preparar_reabertura_da_issue()
        texto = decisao.read_text(encoding="utf-8")
        (origem / "quadro.md").write_text("Situação: selada\n", encoding="utf-8")
        (origem / "selo.md").write_text("Decisão: SELADO\n", encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-1-r2"), "camada-5-r1")
        with patch.object(reg, "anotar_pedido"):
            self.assertIsNone(self.conferir_na_trava(self.declaracao(tarefa="quadro_camada_1_r2__reabertura")))
        # Continua exigindo o destino certo e uma origem só.
        decisao.write_text(texto.replace("camada-1-r2", "camada-1-r3"), encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-1-r3"), "")
        decisao.write_text(texto, encoding="utf-8")
        outra = self.criar_quadro("camada-6", "selada")
        (outra / "abertura.md").write_text("Tamanho: grande\n", encoding="utf-8")
        (outra / "linhas").mkdir()
        (outra / "linhas" / "arquiteto-1.md").write_text("Reabertura: camada-6 -> camada-1-r2\n", encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-1-r2"), "")

    def test_camada_aberta_que_muda_de_caminho_abre_a_reaberta_dela(self):
        # A2: tamanho.md, a camada aberta que muda de caminho vira `camada-<N>-r<n>`; a decisão está na linha dela mesma.
        _, decisao = self.preparar_reabertura_da_issue()
        aberta = self.raiz / ".delta-11/quadro/camada-1-r1"
        (aberta / "selo.md").unlink()
        self.criar_quadro("camada-1-r1", "trabalhando")
        (aberta / "abertura.md").write_text("Tamanho: médio\n", encoding="utf-8")
        (aberta / "linhas").mkdir()
        propria = aberta / "linhas" / "cronos-1.md"
        propria.write_text("Caminho mudou.\n\nReabertura: camada-1-r1 -> camada-1-r2\n", encoding="utf-8")
        decisao.write_text("Parecer sem decisão.\n", encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-1-r2"), "camada-1-r1")
        with patch.object(reg, "anotar_pedido"):
            self.assertIsNone(self.conferir_na_trava(self.declaracao(tarefa="quadro_camada_1_r2__reabertura")))
        # Outra origem não reabre a camada aberta; nem o decisor errado para o tamanho, nem outro destino.
        propria.write_text("Parecer.\n", encoding="utf-8")
        decisao.write_text("Reabertura: camada-5-r1 -> camada-1-r2\n", encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-1-r2"), "")
        decisao.write_text("Parecer.\n", encoding="utf-8")
        propria.rename(aberta / "linhas" / "arquiteto-1.md")
        (aberta / "linhas" / "arquiteto-1.md").write_text("Reabertura: camada-1-r1 -> camada-1-r2\n", encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-1-r2"), "")
        (aberta / "linhas" / "arquiteto-1.md").rename(propria)
        propria.write_text("Reabertura: camada-1-r1 -> camada-1-r3\n", encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-1-r3"), "")

    def test_camada_de_uma_pasta_antiga_que_junta_reabre_pelo_nome_dela(self):
        # O produto antigo só tem a `camada-2-4`, e a conferência manda reabrir cada camada pelo nome dela: a primeira reaberta parte.
        _, decisao = self.preparar_reabertura_da_issue()
        texto = decisao.read_text(encoding="utf-8")
        for situacao, selo in (("trabalhando", ""), ("selada", "Decisão: SELADO\n")):
            with self.subTest(situacao=situacao):
                junta = self.criar_quadro("camada-2-4", situacao)
                (junta / "selo.md").write_text(selo, encoding="utf-8")
                for destino, origem in (("camada-2-r1", "camada-5-r1"), ("camada-3-r1", "camada-5-r1"), ("camada-4-r1", "camada-5-r1"),
                                        ("camada-4-r2", ""), ("camada-6-r1", ""), ("camada-2-4-r1", "")):
                    decisao.write_text(texto.replace("camada-1-r2", destino), encoding="utf-8")
                    self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), destino), origem, destino)
                decisao.write_text("Parecer sem decisão.\n", encoding="utf-8")
                self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-4-r1"), "")
        # Pela chamada inteira do Codex, e a pasta que junta nem chega à trava: o nome da tarefa já não a aceita.
        decisao.write_text(texto.replace("camada-1-r2", "camada-4-r1"), encoding="utf-8")
        with patch.object(reg, "anotar_pedido"):
            self.assertIsNone(self.conferir_na_trava(self.declaracao(tarefa="quadro_camada_4_r1__reabertura")))
        with self.assertRaises(codex.PedidoInvalido):
            self.declaracao(tarefa="quadro_camada_2_4_r1__reabertura")
        # Com a pasta própria da camada, vale ela, e não a que junta: a camada ainda aberta se corrige nela mesma.
        self.criar_quadro("camada-4", "trabalhando")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-4-r1"), "")
        # A pasta própria escrita com maiúscula é a mesma camada: aberta, também se corrige nela; selada, reabre.
        decisao.write_text(texto.replace("camada-1-r2", "camada-3-r1"), encoding="utf-8")
        propria = self.criar_quadro("Camada-3", "trabalhando")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-3-r1"), "")
        self.criar_quadro("Camada-3", "selada")
        (propria / "selo.md").write_text("Decisão: SELADO\n", encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-3-r1"), "camada-5-r1")
        # Num disco que distingue as maiúsculas cabem as duas pastas, `camada-3` e `Camada-3`: basta uma delas aberta para não reabrir.
        # O Mac e o Windows não deixam criá-las juntas: a segunda vem de outra pasta, só na lista.
        gemea = self.raiz.resolve() / "outro-disco" / "camada-3"
        gemea.mkdir(parents=True)
        quadros, listar = propria.parent.resolve(), Path.iterdir
        for selo, origem in (("", ""), ("Decisão: SELADO\n", "camada-5-r1")):
            (gemea / "selo.md").write_text(selo, encoding="utf-8")
            for ordem in (lambda reais: [gemea, *reais], lambda reais: [*reais, gemea]):
                with patch.object(Path, "iterdir", lambda p, ordem=ordem: iter(ordem(list(listar(p))) if p == quadros else list(listar(p)))):
                    self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-3-r1"), origem)
        # A origem é a mesma camada em qualquer caixa das letras, na pasta e na decisão.
        decisao.write_text(texto.replace("camada-5-r1 -> camada-1-r2", "Camada-5-R1 -> Camada-3-r1"), encoding="utf-8")
        self.assertEqual(trava.origem_da_reabertura_nova(self.raiz.resolve(), "camada-3-r1"), "camada-5-r1")
        # A recusa conta os dois destinos que valem.
        self.assertIn("numa pasta antiga que junta camadas", self.conferir_na_trava(self.declaracao(tarefa="quadro_camada_6_r1__reabertura")))

    def test_reabertura_sem_pasta_no_pequeno_vale_a_linha_do_cronos(self):
        _, decisao = self.preparar_reabertura_da_issue("pequeno", "cronos")
        with patch.object(reg, "anotar_pedido"):
            self.assertIsNone(self.conferir_na_trava(self.declaracao(tarefa="quadro_camada_1_r2__reabertura")))
            decisao.rename(decisao.with_name("arquiteto-8.md"))
            self.assertIn("ainda não existe", self.conferir_na_trava(self.declaracao(tarefa="quadro_camada_1_r2__reabertura")))

    def test_pedido_pequeno_parte_sem_a_pasta_como_no_claude_code(self):
        # A pista expressa (19/12): o pedido pequeno tem pasta e CRONOS próprios e nasce com ele, também com uma camada trabalhando.
        self.criar_quadro("camada-3", "trabalhando")
        antes = self.declaracao(tarefa="quadro_pedido_cor_do_botao__pedido")
        self.assertEqual(antes["dados"]["quadro_declarado"], "pedido-cor-do-botao")
        self.assertIsNone(self.conferir_na_trava(antes))
        self.assertFalse((self.raiz / ".delta-11/quadro/pedido-cor-do-botao").exists())  # quem cria a pasta é o CRONOS dela
        self.assertIn("um por vez", self.conferir_na_trava(self.declaracao(tarefa="quadro_pedido_cor_do_botao__pedido")))
        codex.liberar(antes, self.raiz)
        reg.registrar_resultado_codex(self.declaracao(tarefa="quadro_pedido_cor_do_botao__pedido", depois=True,
                                                      resposta='{"task_name":"/root/quadro_pedido_cor_do_botao__pedido"}'))
        self.assertEqual([r["quadro"] for r in reg.registros()], ["pedido-cor-do-botao"])
        # Um nome que não é de pedido continua exigindo a pasta.
        for tarefa in ("quadro_pedidos_x__pedido", "quadro_pedido__x", "quadro_camada_9__pedido"):
            with self.subTest(tarefa=tarefa), self.assertRaises(codex.PedidoInvalido):
                self.declaracao(tarefa=tarefa)

    def test_declaracao_nao_liga_cronos_no_quadro_de_equipe(self):
        # Um CRONOS só conduz todas as equipes: também pelo nome de tarefa do Codex, com a pasta existindo.
        self.criar_quadro("camada-5", "trabalhando")
        self.criar_quadro("funcionalidade-loja")
        pedido = self.declaracao(tarefa="quadro_funcionalidade_loja__equipe")
        self.assertEqual(pedido["dados"].get("quadro_declarado"), "funcionalidade-loja")
        self.assertIn("não tem CRONOS próprio", self.conferir_na_trava(pedido) or "")
        self.assertEqual(reg.registros(), [])

    def test_declaracao_nao_libera_camada_7_durante_medicao(self):
        self.criar_quadro("camada-7", "esperando o tempo até 2999-12-31 23:59")
        pedido = self.declaracao(tarefa="quadro_camada_7__retomada")
        self.assertIn("mede o produto", self.conferir_na_trava(pedido))
        self.assertEqual(reg.registros(), [])

    def test_declaracao_nao_altera_rotas_nem_permite_segundo_cronos(self):
        self.criar_quadro()
        pedido = self.declaracao(agent_type="front", agent_id="front-1")
        self.assertIn("não chama o cronos", self.conferir_na_trava(pedido))
        self.assertEqual(reg.registros(), [])
        reg.gravar("vivo.json", {"motor": "codex", "sessao": "pai-1", "agente": "vivo", "quadro": "camada-2",
            "pid": 123, "trabalhando": True, "ultimo_sinal": time.time()})
        # O estado de processo é a única dependência do sistema operacional substituída neste caso.
        with patch.object(reg, "roda", return_value=True):
            self.assertIn("trabalhando nesta conversa", self.conferir_na_trava(self.declaracao()))

    def test_declaracao_nao_autoriza_spawn_durante_pausa(self):
        self.criar_quadro()
        (self.raiz / ".delta-11/pausa.md").write_text("Situação: pausado\n", encoding="utf-8")
        pedido = self.declaracao(agent_type="cronos", agent_id="cronos-1")
        self.assertIn("pausou o projeto", self.conferir_na_trava(pedido))

    def test_post_preserva_identidade_e_resposta_cua(self):
        resposta = {"isError": False, "content": [{"type": "text", "text": "ok"}]}
        p = evento("mcp__cua_repl__js", {"code": "await tab.getState()"}, depois=True, resposta=resposta)
        self.assertEqual(p.get("tool_use_id"), "call-1")
        self.assertEqual(p.get("tool_response"), resposta)

    def test_erro_json_nao_confirma_spawn_e_replay_nao_duplica(self):
        codex.liberar(self.chamada(), self.raiz)
        reg.registrar_resultado_codex(self.chamada(depois=True, resposta=json.dumps({"isError": True, "agent_id": "filho-1"})))
        self.assertEqual(reg.registros(), [])
        reg.registrar_resultado_codex(self.chamada(depois=True, resposta={"agent_id": "filho-1"}))
        self.assertEqual(reg.registros(), [])

    def test_esteira_do_quadro_mantem_sinal_sem_transcricao_recente(self):
        with patch.object(reg, "esteiras_rodando", return_value=[(["back"], ["camada-2"])]):
            self.assertTrue(reg.ativo({"motor": "codex", "agente": "filho-1", "quadro": "camada-2", "mudou": time.time() - 9000}))

    def test_descendente_do_cronos_da_sinal_sem_contar_outro_projeto(self):
        propria = self.transcricao()
        os.utime(propria, (time.time() - 4000,) * 2)
        filho = propria.parent / "rollout-y-neto.jsonl"
        filho.write_text(json.dumps({"type": "session_meta", "payload": {"id": "neto", "source": {"subagent": {
            "thread_spawn": {"parent_thread_id": "filho-1", "agent_path": "/root/cronos_c2/back"}}}}}) + "\n", encoding="utf-8")
        self.assertTrue(reg.ativo({"motor": "codex", "agente": "filho-1", "conversa_do_agente": str(propria)}))

    def test_primeira_escrita_do_cronos_respeita_camada_antes_do_gancho_de_inicio(self):
        self.raiz = self.raiz.resolve()
        self.iniciar()
        # A lei "Ordem das camadas" vem antes: a Camada 3 só abre com a Camada 2 selada (o selo diz SELADO). Com o selo posto,
        # o que barra a primeira escrita é só o que este caso quer provar: o CRONOS novo ainda não tem o gancho de início.
        selo_da_camada_2 = self.raiz / ".delta-11" / "quadro" / "camada-2" / "selo.md"
        selo_da_camada_2.parent.mkdir(parents=True, exist_ok=True)
        selo_da_camada_2.write_text("Decisão: SELADO\n", encoding="utf-8")
        arquivo = self.transcricao()
        pedido = evento("apply_patch", {"command": "*** Begin Patch\n*** Add File: .delta-11/quadro/camada-3/abertura.md\n+nova\n*** End Patch"},
                        cwd=str(self.raiz), session_id="filho-1", agent_id="filho-1", agent_type="cronos", transcript_path=str(arquivo))
        self.assertIn("CRONOS novo", self.conferir_na_trava(pedido) or "")

    def test_spawn_sem_subagent_start_registra_nome_canonico(self):
        r = self.iniciar()
        self.assertTrue(r["trabalhando"])
        self.assertEqual(r["sessao"], "pai-1")
        self.assertEqual(r["tarefa_canonica"], "/root/cronos_c2")
        self.assertEqual(r["quadro"], "camada-2")
        self.assertEqual(len(reg.registros()), 1)

    def test_post_sem_pre_ou_com_argumentos_trocados_nao_registra(self):
        reg.registrar_resultado_codex(self.chamada(depois=True, resposta={"agent_id": "filho-1"}))
        self.assertEqual(reg.registros(), [])
        codex.liberar(self.chamada(), self.raiz)
        p = self.chamada(depois=True, resposta={"agent_id": "filho-1"})
        p["entrada_original"] = {"task_name": "outro"}
        reg.registrar_resultado_codex(p)
        self.assertEqual(reg.registros(), [])

    def test_post_nao_troca_quadro_resolvido_nem_nome_retornado(self):
        self.criar_quadro()
        antes = self.declaracao()
        codex.liberar(antes, self.raiz)
        depois = self.declaracao(depois=True, resposta='{"task_name":"/root/quadro_camada_2__retomada"}')
        depois["dados"]["quadro_declarado"] = "camada-3"
        reg.registrar_resultado_codex(depois)
        self.assertEqual(reg.registros(), [])
        codex.liberar(antes, self.raiz)
        reg.registrar_resultado_codex(self.declaracao(depois=True, resposta='{"task_name":"/root/uma_tarefa_diferente"}'))
        self.assertEqual(reg.registros(), [])

    def test_interrupcao_so_depois_do_sucesso_e_retomada_reabre(self):
        r = self.iniciar()
        args = {"target": "/root/cronos_c2"}
        antes = evento("collaboration.interrupt_agent", args, tool_use_id="parar-1")
        self.assertTrue(antes.get("confirmar_depois"))
        codex.liberar(antes, self.raiz)
        self.assertTrue(reg.registros()[0]["trabalhando"])
        reg.registrar_resultado_codex(evento("collaboration.interrupt_agent", args, depois=True,
            resposta={"previous_status": "running"}, tool_use_id="parar-1"))
        self.assertFalse(reg.registros()[0]["trabalhando"])
        args = {"target": "/root/cronos_c2", "message": "continue"}
        codex.liberar(evento("collaboration.followup_task", args, tool_use_id="retomar-1"), self.raiz)
        reg.registrar_resultado_codex(evento("collaboration.followup_task", args, depois=True,
            resposta="", tool_use_id="retomar-1"))
        self.assertTrue(reg.registros()[0]["trabalhando"])
        self.assertEqual(reg.registros()[0]["agente"], r["agente"])

    def test_retomada_regrava_processo_e_sinal_recente_prova_a_conversa(self):
        """A issue #19: depois da retomada, o vigia dizia que a conversa fechou com o CRONOS respondendo."""
        self.iniciar()
        args = {"target": "/root/cronos_c2"}
        codex.liberar(evento("collaboration.interrupt_agent", args, tool_use_id="parar-2"), self.raiz)
        reg.registrar_resultado_codex(evento("collaboration.interrupt_agent", args, depois=True,
            resposta={"previous_status": "running"}, tool_use_id="parar-2"))
        args = {"target": "/root/cronos_c2", "message": "continue"}
        with patch.object(reg, "processo_da_conversa", lambda: 456):
            codex.liberar(evento("collaboration.followup_task", args, tool_use_id="retomar-2"), self.raiz)
            reg.registrar_resultado_codex(evento("collaboration.followup_task", args, depois=True,
                resposta="", tool_use_id="retomar-2"))
        r = reg.registros()[0]
        self.assertTrue(r["trabalhando"])
        self.assertEqual(r["pid"], 456)
        # O processo do Codex vivo, a conversa do ATLAS parada (ele espera o CRONOS) e o agente com sinal recente: a conversa roda.
        with patch.object(reg, "roda", lambda pid, programa="", sessao="": not sessao), patch.object(reg, "ativo", lambda registro: True):
            self.assertTrue(reg.conversa_roda(r))
        with patch.object(reg, "roda", lambda pid, programa="", sessao="": not sessao), patch.object(reg, "ativo", lambda registro: False):
            self.assertFalse(reg.conversa_roda(r))
        with patch.object(reg, "roda", lambda *a: False), patch.object(reg, "ativo", lambda registro: True):
            self.assertFalse(reg.conversa_roda(r))  # o processo do Codex fechou: caiu de verdade

    def test_falha_e_post_de_outra_sessao_nao_param_agente(self):
        self.iniciar()
        args = {"target": "/root/cronos_c2"}
        codex.liberar(evento("interrupt_agent", args, tool_use_id="stop-1"), self.raiz)
        for resposta, sessao in (({"error": "not found"}, "pai-1"), ({"previous_status": "running"}, "outra")):
            reg.registrar_resultado_codex(evento("interrupt_agent", args, depois=True, resposta=resposta,
                tool_use_id="stop-1", session_id=sessao))
        self.assertTrue(reg.registros()[0]["trabalhando"])

    def test_atividade_de_outro_projeto_nao_mantem_cronos_vivo(self):
        pasta = self.raiz / "sessions/2026/11/25"
        pasta.mkdir(parents=True)
        propria = pasta / "rollout-x-filho-1.jsonl"
        propria.write_text(json.dumps({"type": "session_meta", "payload": {"id": "filho-1"}}) + "\n", encoding="utf-8")
        os.utime(propria, (time.time() - 4000,) * 2)
        (pasta / "rollout-y-outro.jsonl").write_text(json.dumps({"type": "session_meta", "payload": {"id": "outro"}}) + "\n", encoding="utf-8")
        self.assertFalse(reg.ativo({"motor": "codex", "agente": "filho-1", "conversa_do_agente": str(propria)}))

    def transcricao(self, agente="filho-1"):
        pasta = self.raiz / "sessions/2026/11/25"
        pasta.mkdir(parents=True, exist_ok=True)
        propria = pasta / f"rollout-x-{agente}.jsonl"
        propria.write_text(json.dumps({"type": "session_meta", "payload": {"id": agente,
            "source": {"subagent": {"thread_spawn": {"parent_thread_id": "pai-1", "agent_path": "/root/cronos_c2"}}}}}) + "\n", encoding="utf-8")
        return propria

    def gancho(self, tipo, agente="filho-1", **mais):
        pedido = motor.traduzir({"hook_event_name": tipo, "session_id": "pai-1", "agent_id": agente, "agent_type": "cronos", **mais}, "codex")
        with patch.object(motor, "ler", return_value=pedido), patch.object(reg, "anotar_sono"):
            cronos_vivo.main()

    def test_stop_com_uuid_encontra_spawn_que_devolveu_so_task_name(self):
        self.iniciar()
        arquivo = self.transcricao()
        self.gancho("SubagentStop", agent_transcript_path=str(arquivo))
        self.assertEqual(len(reg.registros()), 1)
        self.assertEqual(reg.registros()[0]["agente"], "filho-1")
        self.assertFalse(reg.registros()[0]["trabalhando"])

    def test_primeira_ferramenta_do_filho_vincula_uuid_ao_nome_da_tarefa(self):
        self.iniciar()
        arquivo = self.transcricao()
        reg.registrar_resultado_codex(evento("Bash", {"command": "pwd"}, depois=True, resposta="/produto",
            session_id="filho-1", agent_id="filho-1", agent_type="cronos", transcript_path=str(arquivo)))
        self.assertEqual(len(reg.registros()), 1)
        self.assertEqual(reg.registros()[0]["agente"], "filho-1")
        self.assertEqual(reg.registros()[0]["tarefa_canonica"], "/root/cronos_c2")
        self.assertEqual(reg.registros()[0]["conversa_do_agente"], str(arquivo))

    def test_stop_antes_do_post_spawn_nao_ressuscita_e_nao_soma_duas_vezes(self):
        reg.anotar_pedido("camada-2", "pai-1", "cronos_c2")
        codex.liberar(self.chamada(), self.raiz)
        self.transcricao()
        self.gancho("SubagentStart")
        r = reg.registros()[0]
        r["inicio_da_vez"] = time.time() - 100
        reg.gravar(reg.nome_do_registro(r["agente"]), r)
        self.gancho("SubagentStop")
        trabalho = reg.trabalho("camada-2")
        self.gancho("SubagentStop")
        reg.registrar_resultado_codex(self.chamada(depois=True, resposta={"task_name": "/root/cronos_c2"}))
        self.assertFalse(reg.registros()[0]["trabalhando"])
        self.assertEqual(reg.trabalho("camada-2"), trabalho)

    def test_start_atrasado_depois_do_stop_nao_ressuscita(self):
        self.iniciar()
        arquivo = self.transcricao()
        self.gancho("SubagentStop", agent_transcript_path=str(arquivo))
        self.gancho("SubagentStart")
        self.assertFalse(reg.registros()[0]["trabalhando"])

    def test_followup_finalizado_antes_do_post_nao_ressuscita(self):
        self.iniciar()
        arquivo = self.transcricao()
        args = {"target": "/root/cronos_c2", "message": "continue"}
        codex.liberar(evento("followup_task", args, tool_use_id="follow-2"), self.raiz)
        self.gancho("SubagentStop", agent_transcript_path=str(arquivo))
        reg.registrar_resultado_codex(evento("followup_task", args, tool_use_id="follow-2", depois=True, resposta=""))
        self.assertFalse(reg.registros()[0]["trabalhando"])

    def test_conclusao_posterior_nao_reavisa_linhas_antigas_mas_novas_contam(self):
        pasta = self.raiz / ".delta-11/quadro/camada-2/linhas"
        pasta.mkdir(parents=True)
        (pasta.parent / "quadro.md").write_text("Situação: aberto\n", encoding="utf-8")
        for nome, texto, idade in (("cronos-2.md", "trabalhando", 8000), ("shield-23.md", "trabalhando", 7000),
                                  ("cronos-10.md", "encerrado: pedido feito", 6000)):
            a = pasta / nome
            a.write_text("Situação: " + texto + "\n", encoding="utf-8")
            os.utime(a, (time.time() - idade,) * 2)
        self.assertEqual(reg.parados_no_meio(self.raiz), [])
        a = pasta / "front-30.md"
        a.write_text("Situação: trabalhando\n", encoding="utf-8")
        os.utime(a, (time.time() - 3000,) * 2)
        avisos = reg.parados_no_meio(self.raiz)
        self.assertEqual(len(avisos), 1)
        self.assertIn("front-30.md", avisos[0])
        self.assertNotIn("shield-23.md", avisos[0])

    def test_encerramento_sem_conclusao_nao_esconde_trabalho_pendente(self):
        pasta = self.raiz / ".delta-11/quadro/camada-2/linhas"
        pasta.mkdir(parents=True)
        (pasta.parent / "quadro.md").write_text("Situação: aberto\n", encoding="utf-8")
        for nome, texto, idade in (("shield-23.md", "trabalhando", 7000), ("cronos-10.md", "encerrado: falhou", 6000)):
            a = pasta / nome
            a.write_text("Situação: " + texto + "\n", encoding="utf-8")
            os.utime(a, (time.time() - idade,) * 2)
        self.assertIn("shield-23.md", reg.parados_no_meio(self.raiz)[0])


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    unittest.main()
