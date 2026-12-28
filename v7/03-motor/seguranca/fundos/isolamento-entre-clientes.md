# Isolamento entre clientes — arquivo fundo de auditoria

## O que procurar no código

Método: escolha um registro protegido e desenhe gravação, consulta, cache, índice, evento, exportação, reserva, exclusão e restauração, marcando quem acessa e de qual cliente em cada seta. Comece por clientes de serviço, tarefas em segundo plano, migrações, unicidade global e chaves de cache.

**Consulta sem dono.** Busca, alteração ou exclusão só pelo identificador; lista, contagem, agregação, junção e relação aninhada sem filtro; `sem escopo` explícito; contexto ausente que significa "todos".

**Cliente vindo do pedido** (corpo, parâmetro, cabeçalho, subdomínio) sem conferir o vínculo do usuário.

**Divergência entre regra e consulta.** Regra por linha no banco (row-level security) ausente, com condição sempre verdadeira, ou ignorada porque a aplicação é dona da tabela ou usa credencial de serviço. Visão que roda com poderes do dono; função privilegiada exposta, sem caminho de busca de nomes fixo ou sem conferir o chamador; tabela criada sem proteção na mesma migração. A regra da aplicação e a do banco usam o mesmo critério?
- Visão no esquema exposto sem `security_invoker = true` (Postgres 15 ou mais novo); em versão anterior, sem revogar `anon` e `authenticated` nem mover para esquema não exposto (conferido em 26/12/2026; confira na documentação oficial).
- Cliente posto em variável do banco por `SET` na conexão, e não por `SET LOCAL` na transação; política sem `current_setting('app.tenant_id')` em `USING` e em `WITH CHECK`; variável vazia que libera.
- Modelo de isolamento sem critério escrito: coluna de cliente para muitos pequenos, esquema por cliente para quantidade média, banco por cliente para poucos, grandes ou regulados.

**Segundo objeto.** Identificador de pai, destino, membro ou anexo gravado sem autorizar.

**Resolvedor genérico.** Carregar qualquer tipo por identificador global, apelido ou referência polimórfica sem a política do tipo resolvido.

**Chaves compostas.** Cache, trava, deduplicação, idempotência, caminho de arquivo e identificador de documento de busca sem cliente; separador, maiúsculas, corte ou resumo que igualam chaves de dois clientes.

**Paginação.** Cursor devolvido pelo aparelho sem integridade nem vínculo com usuário, cliente e filtro; regra aplicada só na primeira página.

**Arquivos.** Sem prefixo do cliente; link assinado para qualquer chave recebida; link que continua valendo após mudança de permissão; listagem de diretório ou depósito aberta; nome original, caminho interno ou localização em metadados. Link assinado que não fixa operação, objeto, versão exata, quem usa, prazo e cliente.

**Busca e busca por significado** (vetores para assistentes de inteligência artificial). Índice único sem filtro obrigatório dentro da consulta; filtro depois (contagens e facetas vazam existência); chave administrativa no aparelho; motor exposto sem autenticação; documento inteiro devolvido; assistente que recupera trechos de todos e confia no texto de instrução; exclusão não propagada.
- Índice que recebe a tabela inteira: só os campos buscados e mostrados; CPF, e-mail ou nota interna fora; dado pessoal necessário exige índice cifrado em repouso.
- Campos pesquisados, destacados e devolvidos sem lista fechada: o trecho destacado devolve campo interno.
- Tela que consulta o motor direto: chave por usuário gerada no servidor, com filtro embutido e validade curta (nós usamos 1 hora): Secured API Key com `validUntil` no Algolia, tenant token com `exp` no Meilisearch; sem validade, vale até apagar a chave mãe (conferido em 26/12/2026; confira na documentação oficial).
- Permissão por documento e por campo conta só se estiver no plano contratado: no Elasticsearch é paga (Platinum e Enterprise); no OpenSearch vem no plugin de segurança sem custo (conferido em 26/12/2026; confira na documentação oficial).

**Fila e tarefas.** Mensagem sem cliente; consulta global agindo por um cliente; nova tentativa que recria dado apagado; destino de notificação gravado e não revalidado após transferência ou exclusão.

**Tempo real.** Conexão aceita sem autenticação; envio global; entrada em sala sem autorização; nome de canal previsível; presença revelando membros; eventos de exclusão que escapam da regra do banco; no Supabase Realtime a regra por linha não filtra `DELETE` e o `old` traz só a chave primária, então tabela sensível fora da publicação, nada pessoal na chave e canal privado (conferido em 26/12/2026; confira na documentação oficial); inscrição que continua após remoção do membro.

**Exportação, reserva, restauração, importação.** Inclui outros clientes, campos proibidos ou apagados; download do arquivo final sem autorização; importação sobrescreve ou cria no cliente alheio; restauração devolve membros e permissões revogados.

**Migração.** Registros antigos sem dono; identificadores que colidem; leitores novo e velho com padrões diferentes. Com banco ou esquema por cliente, a lista de quem migrou e de quem falhou fica no fundo de cópia de segurança e incidente.

**Ciclo de vida.** Exclusão lógica ignorada por consulta direta, relação, link ou trabalhador; identificador reutilizado antes de sumirem as referências; nome recriado herdando permissões; sobras de envio cancelado ainda acessíveis.

**Vazamento indireto.** Registros, métricas, análise de uso e despejos de memória com conteúdo privado lidos por mais gente; erros, filtros, ordenação ou "já existe" que revelam dados de outro; relatórios agregados de grupos minúsculos.

**Estado compartilhado.** Variável global, conexão do banco com contexto de sessão, trabalhador reaquecido ou cliente em memória levando o cliente anterior.

**Retirada de acesso e de consentimento.** Cada lugar que guarda a decisão (cache, réplica, ficha de sessão, resultado pronto) tem prazo escrito para parar de permitir; a cópia guarda hora, plano e alcance da original; leitura falha ou vazia nega.

**Criação de cliente.** Conta, dono, papéis e regras numa operação só; se um passo falha, desfaz tudo e não sobra cliente sem dono ou sem regra.

**Conta ao longo do painel de controle.** Da entrada à fila, ao operador e ao provedor, a conta vem do contexto autenticado, não muda e é conferida contra o recurso final; operador compartilhado não resolve com a própria identidade referência escrita por cliente.

**Configuração escrita por cliente é entrada dele.** Regra, roteiro, endereço, modelo ou ajuste gravado por um cliente que roda com o poder da plataforma ou alcança outro cliente é achado, não "configuração do dono".

**Teto por cliente no banco.** Máximo de conexões e tempo máximo de consulta para cada cliente; sem isso, um relatório pesado para o produto de todos.

**Só se o produto aceita domínio próprio do cliente.** Certificado emitido e renovado sozinho para cada domínio; domínio removido perde o certificado e a rota.

## Como atacar com o produto ligado
Só em cópia local, com clientes e dados de teste marcados por palavras únicas.
1. Como A, repita cada operação com identificadores de B, inclusive em lote e anexos.
2. Busque a marca de B; compare contagens e sugestões.
3. Aqueça o cache como B e peça como A.
4. Conecte ao tempo real como A e peça canais de B; observe o que chega enquanto B altera e apaga.
5. Escute como A enquanto B apaga linha: não chega nada, ou só uma chave sem significado.
6. Exporte como A e procure a marca de B; troque o identificador do download.
7. Altere cursor e cliente enviados.
8. Remova um membro e use a sessão, o link e a inscrição antigos.
9. Apague, restaure e procure em todas as cópias.
10. Consulte cada visão como A: só linhas de A.
11. Na mesma conexão, rode pedido de A e depois outro sem contexto: zero linhas; grave linha de B no contexto de A: recusado.
12. Com link de leitura, tente gravar, troque o objeto e use o link antigo após substituir o arquivo: recusados.
13. Com a chave de busca de A, peça filtro de B e repita depois do prazo: recusado.
14. Busque palavra que só existe em campo interno e veja se o destaque a devolve.
15. Dispare consultas pesadas como A e meça a demora de B.
16. Interrompa a criação de um cliente no meio: nada sobra.
17. Como A, escreva no painel o nome do recurso de B: recusado.
18. Retire o acesso de um membro e meça em quanto tempo cada cópia para de permitir.

## Alarmes falsos comuns
- Tabela pública por intenção (catálogo): exija que esteja documentada.
- Filtro aplicado por regra do banco que cobre este caminho e esta credencial.
- Operação de equipe da plataforma autorizada e registrada.
- Retenção por lei ou reserva com prazo declarado: preferência de retenção não é, sozinha, falha.
- Comportamento de armazenamento externo não visível: marque "precisa validar".
- "É configuração" não descarta achado quando quem escreveu a configuração é um cliente e o efeito alcança outro cliente ou a plataforma.

Reporte com: quem, qual dado, de quem, qual caminho diverge da regra, e prova com dois clientes.

## Gravidade
- **Crítico:** um cliente lê, altera ou apaga dado de outro por consulta, arquivo, busca, canal, exportação ou visão do banco.
- **Alto:** chave de cache ou fila sem cliente; contexto do cliente que sobra na conexão; criação de cliente pela metade; sem teto de consulta por cliente; exclusão que deixa cópias acessíveis; ausência de teste cruzado; erro que expõe dado alheio.
- **Médio:** evento de exclusão com pouco dado; limites de uso globais, sem separação por cliente.
- **Baixo:** modelo de isolamento sem documentação.
