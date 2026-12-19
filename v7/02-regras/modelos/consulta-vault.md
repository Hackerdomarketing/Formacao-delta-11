# Base de consulta — Dados

## Acesso por registro

Vincule a leitura à identidade autenticada e à relação de posse ou pertencimento registrada no banco. Aplique a proteção também a registros relacionados expostos por uma consulta. Compare o resultado para o dono, para outra conta e para quem não entrou, conforme a regra.

## Dados que já existem

Para tornar um campo obrigatório, crie espaço para ele, preencha os registros existentes e só então imponha a restrição. Confira versões do produto que podem coexistir durante a troca. Use uma cópia de teste representativa e preserve um caminho de volta.

## Busca e custo

Se a consulta filtra ou ordena repetidamente, veja o plano de execução com dados representativos antes de incluir um índice. Avalie o efeito nas consultas e nas escritas.

## As contas de teste (todo produto com login)
- `docs/contas-de-teste.md`: um papel por conta (quem administra, quem usa, quem não tem acesso, quando houver papéis, e uma conta vazia), com e-mails `@exemplo.com` e nenhuma senha. A conta de teste que a base já traz (`teste@exemplo.com`) é a de quem usa.
- Um programa de dados de teste que cria essas contas e os dados delas: roda duas vezes sem duplicar e se recusa a rodar fora do ambiente local ou de teste.
- As senhas, geradas ao acaso, só no `.env` (que nunca vai ao GitHub); o `.env.example` traz só os nomes.
- Com pagamento: só as chaves e os cartões de teste do serviço de pagamento, nunca um cartão real.
- Só quando o produto vai para uma loja (Apple, Google Play, loja de extensões) e tem login: a conta do revisor, criada por programa no ambiente publicado, com senha longa, sem verificação em duas etapas, sem expirar e com dados de exemplo em todas as funções. Os dados dela vão no formulário da loja, e alguém entra com ela na mesma versão antes de enviar.

## Chaves do banco

O acesso por registro protege o banco quando o app usa a chave publicável (a `anon`). A chave de serviço (no Supabase, a service_role) ignora essas regras: só no servidor, lida do ambiente, nunca num arquivo do git nem no código do navegador. A esteira recusa uma chave de serviço escrita em qualquer arquivo.
