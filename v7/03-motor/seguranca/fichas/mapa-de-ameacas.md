# Mapa de ameaças

**Vale para:** a fase de arquitetura de qualquer software, antes de construir, e a cada mudança que crie entrada, dado sensível ou parceiro. **Não se aplica quando:** a mudança não toca entrada, dado, permissão nem dinheiro.

## Nunca pode faltar

1. As quatro perguntas respondidas por escrito: o que estamos construindo; o que pode dar errado; o que vamos fazer; fizemos um trabalho bom o bastante.
2. Três perguntas ao dono: qual o pior desastre; o que pode ser ignorado, e por quê; que prova ele exige para agir.
3. Decisões caras de mudar tomadas antes do código: login, isolamento entre clientes, guarda dos segredos, dinheiro.
4. Mapa de entradas e fronteiras de confiança (onde o dado passa de quem merece menos confiança para quem merece mais).
5. Fato não confirmado marcado como "(suposto)", nunca tratado como certo.

## Como fazer

- Descreva o sistema e o que não é publicado.
- Liste atores (do menos ao mais confiável, e o que cada um controla) e bens a proteger.
- Desastres concretos, de 3 a 8, em linguagem do dono: "um cliente lê os objetos de outro pela exportação". Riscos aceitos só os que o dono declarar, com motivo e data.
- Liste as entradas: pedidos, mensagens, arquivos, argumentos, configuração, links, agenda, dependências, esteira e modelo de inteligência artificial. Para cada uma: quem alcança, o que envia, onde chega, regra que sempre vale.
- Responda: que dados, base legal, prazo e exclusão; quem acessa; terceiros e países; onde se decide permissão; como se separam clientes; o que se registra; o que acontece na falha; onde fica o segredo que abre os outros; como se trata saída gerada.
- Classifique dados: público, interno, confidencial, restrito.
- Pergunte o que o código não mostra: exposto à internet? um ou vários clientes? há intermediário e que cabeçalhos ele define? que canais internos carregam identidade? o que vem ligado de fábrica?
- Cada ameaça vira controle e teste, ou decisão em aberto.
- Ao atualizar, proponha ao lado do mapa lido pelo dono; aviso fechado e regra faltante entram com motivo; removida, a entrada fica "aposentada", sem renumerar.

## Como saber que ficou bom

- Cada entrada lista seus arquivos, a regra verificável, o arquivo e a função que a impõe, e o teste previsto, inclusive o de recusa.
- Cada desastre temido aponta o controle que o impede.
- Um leitor novo sabe onde cada permissão é decidida.
- Decisões em aberto têm dono e prazo.
- Sem segredo, falha ainda aberta, nome interno de máquina nem nome de cliente no documento; no máximo 250 linhas.

## Erros comuns

- Lista genérica de ataques sem ligação com o produto.
- Escrever como existente um controle que ninguém viu.
- Esquecer exportação, lote, fila, tarefa agendada, painel interno e recuperação de conta.
- Nunca atualizar o mapa.
- Usar o mapa como venda nos olhos: defeito grave fora dele ainda se relata.
