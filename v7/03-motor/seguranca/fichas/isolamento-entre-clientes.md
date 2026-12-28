# Isolamento entre clientes

**Vale para:** todo software que guarda dados de mais de um usuário, empresa ou espaço (cliente, em inglês tenant), inclusive aplicativos com dados sincronizados. **Não se aplica quando:** cada instalação é de um só dono e nada é compartilhado em servidor.

## Nunca pode faltar
1. O cliente do pedido vem da sessão autenticada, nunca de campo, cabeçalho, parâmetro ou subdomínio.
2. Toda leitura, gravação, exclusão, contagem e lista filtra por dono, também em relações, importações e rotinas administrativas.
3. Defesa em duas camadas: filtro obrigatório na aplicação e regra por linha no próprio banco, quando ele oferece.
4. Cópias derivadas (cache, busca, arquivos, fila, tempo real, exportação, registros) carregam o cliente e aplicam a mesma regra.
5. Exclusão e revogação alcançam todas as cópias.
6. Há teste automático com dois clientes provando que um não alcança o outro.

## Como construir
- Modelo de isolamento escrito antes da primeira tabela.
- Acesso a dados por camada que exige o cliente; sem ele, erro.
- Banco: a aplicação não se conecta como dono nem superusuário; toda tabela ou visão nova nasce protegida; visão com `security_invoker = true`.
- Cliente lido de variável do banco: `SET LOCAL` dentro da transação, nunca na conexão; variável vazia nega.
- Criar cliente (conta, dono, papéis, regras) numa operação só, desfeita inteira se um passo falhar.
- Chave de cache: tipo, ambiente, cliente e identificador, sem ambiguidade.
- Arquivo em pasta do cliente; link assinado só após conferir o dono, com validade curta, preso à operação, ao objeto e à versão.
- Busca: filtro montado no servidor, dentro da consulta; chave administrativa nunca no aparelho; tela que consulta o motor direto usa chave por usuário com filtro embutido e validade curta; índice só com os campos buscados e mostrados.
- Fila: a mensagem leva o cliente; o trabalhador define o contexto e reconfere.
- Tempo real: autentique na abertura, autorize cada canal, nunca envie para todos.
- Segundo objeto citado no pedido (pasta, anexo, responsável) também é conferido.
- Ciclo do dado: liste onde cada dado nasce, é copiado, exportado, guardado em reserva e apagado.

## Como provar
Escreva antes da proteção; o teste reprova sem ela e passa com ela. Crie os clientes A e B.
- A tenta ler, listar, alterar e apagar cada recurso de B: nada volta nem muda.
- A busca palavra que só existe em B: zero resultados e zero na contagem.
- A entra no canal de B: recusado.
- Pedido com o cliente B forçado no corpo: ignorado ou recusado.
- Consulte o cache como B e depois como A.
- Apague um item e procure na busca, cache, arquivos e exportação.

## Erros comuns
- Ter a coluna de dono e esquecer o filtro numa consulta.
- Filtrar na aplicação depois da busca.
- Cliente de serviço ou rotina em segundo plano que ignora as regras.
- Unicidade global que revela ou colide dados.
- Apagar só no banco principal.
