# Base de consulta — Servidor

## Decisão sobre a ação

Identifique a pessoa, valide os dados recebidos e confira permissão sobre o registro antes de alterar estado. Um identificador enviado pela tela identifica o registro. A permissão vem da pessoa autenticada e das regras do produto.

## Resposta da operação

Use os erros e campos previstos no contrato. Devolva só o que o consumidor precisa. Guarde detalhes técnicos em registro filtrado. Diferencie entrada inválida, acesso recusado e dependência indisponível.

## Repetição e serviços lentos

Limite a espera pelo serviço externo. Antes de repetir uma escrita após uma resposta perdida, verifique se ela já ocorreu com a mesma chave de operação. Se o efeito for incerto e não houver como evitar duplicação, encaminhe a falha para resolução em vez de repetir no escuro.
