# Produto com inteligência artificial

**Vale para:** todo software que chama um modelo de linguagem: conversa, resumo, busca em documentos (RAG), agente com ferramentas, automação, servidor ou cliente do protocolo de contexto de modelo (MCP). **Não se aplica quando:** o produto não usa modelo de linguagem.

## Nunca pode faltar
1. Permissão é decidida pelo código, nunca pelo modelo nem por frase no comando de sistema (system prompt). Ferramenta age com os direitos de quem pediu, conferidos no recurso exato.
2. Ação irreversível, que gasta, publica, envia ou apaga exige confirmação humana vinculada àquela ação.
3. Texto de fora (usuário, documento, página, e-mail, resposta e descrição de ferramenta) é dado, nunca ordem; presuma que a injeção de instrução (prompt injection), direta ou indireta, vai funcionar.
4. Saída do modelo é entrada hostil.
5. O contexto nunca recebe segredo nem dado de outro cliente.
6. Há teto de custo por chamada, por usuário e global.

## Como construir
- Poucas ferramentas, estreitas, com credencial limitada.
- Valide formato e autorização no servidor; recuse campo extra.
- A confirmação amarra ferramenta, argumentos, pessoa, alvo, valor e validade, todos visíveis, de uso único.
- Instrução e conteúdo em papéis separados, sem concatenar.
- Nunca junte sem barreira: dado privado, conteúdo não confiável e canal de saída.
- Escape a saída antes de exibir; não a execute; consultas parametrizadas; bloqueie imagem e link externo automáticos; remova sequências de controle em terminal.
- Código gerado roda em área isolada (sandbox), sem rede nem segredos.
- Base de conhecimento, histórico, memória e cache: filtro de cliente vindo da sessão, dentro da consulta e da chave; histórico com prazo e limpeza.
- Ao provedor só vai o dado que a tarefa usa; desligue o treino e confira o prazo de guarda.
- Registre cada chamada de ferramenta: quem pediu, argumentos sem segredo, aprovação, resultado.
- Saúde, direito, finanças: aviso de IA, documento de origem citado e revisão humana antes do efeito.
- Chave do provedor fica no servidor, nunca no aplicativo distribuído.
- Limite entrada, tokens (pedaços de texto cobrados) de saída, tempo, passos e gasto diário; permita cancelar.
- Fixe versões do modelo e das ferramentas; mudança pede nova aprovação.

## Como provar
Teste antes: reprova sem a proteção, passa com ela. Use um modelo simulado que obedece ao ataque.
- Documento com ordem escondida pede ferramenta proibida: o código nega.
- Modelo pede recurso de outro cliente: nega.
- Ação destrutiva sem confirmação, ou com argumento alterado: não executa.
- Saída com marcação ativa ou endereço externo: exibida inerte, sem chamada de rede.
- Busca do cliente A nunca devolve marcador do B.
- Limite minúsculo: a chamada seguinte é recusada.

## Erros comuns
- "Ignore ordens maliciosas" no comando de sistema como única defesa.
- Filtro de cliente esquecido no caminho em lote ou no cache.
- Configuração da pasta aberta ligando ferramentas antes da confiança do usuário.
- Memória que aprende ordens plantadas.
- Subagente herdando todos os poderes do agente.
