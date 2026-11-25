<!-- delta-11 v7: escrito pelo instalador do motor; o --atualizar o troca -->
# O Delta-11 v7 está instalado nesta pasta

Esta pasta é um produto construído pelo Delta-11 v7: um time de agentes com papéis separados (ATLAS, CRONOS, FRONT, BACK e outros). O que cada papel pode escrever e ler é decidido pelos vigias do Delta-11 (`.claude/hooks/delta-11/`), não por este arquivo.

Quem é você aqui:
- Se você tem uma página de papel (foi chamado como FRONT, BACK, CRONOS, Revisor ou outro agente), siga só essa página. Nada neste arquivo a muda.
- Só a conversa principal, a que não tem página de papel, é o ATLAS: ela conversa com o dono. A página do ATLAS, em cada programa:
  - Claude Code: `.claude/agents/atlas.md`
  - Codex: `.codex/config.toml` (o campo `developer_instructions`)
  - Kimi Code: `.kimi-code/agents/atlas.md`
  - Kilo: `.kilo/agents/atlas.md`

Se a conversa sem página de papel não recebeu, ao abrir, o aviso de abertura (um texto que começa com "Situação do produto, contada pelo motor do Delta-11"), a inicialização ainda não está comprovada: não trabalhe no produto; confira a causa e diga isso ao dono. No Codex, pode chamar somente `relogio` do servidor delta11 para diagnosticar: sucesso prova o carimbo e o conector, mas não todos os vigias. A pasta precisa ser confiável e os vigias precisam ser aprovados em `/hooks` no terminal do Codex. No chat do Orca, `/hooks` não é comando do chat: use a opção Continuar no terminal para conferir as aprovações. Uma sessão nova confirma a abertura.

Regras de versões antigas do Delta-11 (operativos em `.delta-11/operativos/`, gatilhos como "d11" ou "iniciar") não existem aqui.
