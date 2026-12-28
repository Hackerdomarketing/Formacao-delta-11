# Índice das fichas de segurança

Cada assunto tem dois arquivos com o mesmo nome: `fichas/<assunto>.md` (curto, para quem constrói e para quem audita) e `fundos/<assunto>.md` (longo, só para quem audita: INSPETOR e DESTRUIDOR, na camada 6).

Como usar: ache na coluna "Abra quando o trabalho toca" o que a tarefa mexe e leia só essas fichas. Assunto que o produto não tem: escreva "não se aplica", com o motivo. As fichas valem para qualquer tipo de software; a coluna "Tipos" só diz onde o assunto aparece mais.

| Assunto | Abra quando o trabalho toca | Tipos | Camadas | Quem constrói | Assunto do manifesto |
|---|---|---|---|---|---|
| `mapa-de-ameacas` | arquitetura; entrada, dado sensível ou parceiro novo | todos | 2 | CRONOS ou ARQUITETO | — |
| `controle-de-acesso` | quem pode o quê; papéis; painel administrativo; chave de funcionalidade | todos com mais de um poder | 2, 3, 5, 6 | ENGINE, BACK | `login-ou-permissao` |
| `login-e-sessao` | conta, senha, sessão, ficha de sessão, recuperação de acesso | todos com identidade, também programa local com conta | 2, 3, 6 | ENGINE | `login-ou-permissao` |
| `isolamento-entre-clientes` | dado de mais de um usuário ou empresa; busca; exportação | servidor, aplicativo sincronizado | 2, 3, 5, 6 | VAULT, ENGINE | `login-ou-permissao`, `dado-pessoal` |
| `entradas-hostis` | dado de fora guardado, executado, mostrado ou exportado para planilha; comando; caminho; consulta | todos | 3, 4, 5, 6 | dono do território | `dado-de-fora` |
| `tela-e-navegador` | conteúdo interpretado na tela; página de terceiros; formulário; mensagens entre partes | site, extensão, tela embutida | 3, 5, 6 | FRONT, FORM | `dado-de-fora` |
| `envio-de-arquivos` | receber, abrir, descompactar, guardar ou entregar arquivo | todos | 3, 5, 6 | ENGINE, VAULT | `envio-de-arquivo` |
| `segredos-e-chaves` | senha, chave, ficha de sessão, credencial, chamada autenticada a outro servidor, registro que pode vazar, documento ou mensagem montados por modelo | todos | 2, 3, 4, 7 | dono do território | `chave-ou-segredo` |
| `dinheiro-e-cobranca` | preço, cupom, saldo, aviso de pagamento, reembolso, comissão, repasse, prazo que segura dinheiro, liberação do que foi pago | todo produto que cobra | 2, 3, 5, 6 | BACK, ENGINE | `dinheiro` |
| `dado-pessoal` | dado de pessoa: guardar, enviar, registrar, medir, exportar, apagar | todos | 2, 4, 5, 6 | VAULT, BACK | `dado-pessoal` |
| `limites-de-uso-e-custo` | pedido repetido, serviço pago por uso, recurso que esgota | servidor, automação | 4, 6 | ENGINE | — |
| `filas-mensagens-e-tempo-real` | fila, tarefa agendada, aviso de outro sistema, tempo real | servidor, automação | 4, 5, 6 | ENGINE | `dado-de-fora` |
| `notificacoes-e-email` | e-mail, mensagem, notificação, ligação enviada a alguém | todos que enviam | 4, 5, 6 | ENGINE, BACK | `dado-pessoal` |
| `produto-com-inteligencia-artificial` | modelo de linguagem, agente com ferramentas, busca em documentos | todos que usam modelo | 3, 5, 6 | ENGINE, BACK | `dado-de-fora` |
| `publicacao-e-infraestrutura` | ir ao ar, empacotar, esteira de publicação, conexão, atualização | todos | 4, 6, 7 | SHIELD, ENGINE | `chave-ou-segredo` |
| `copia-de-seguranca-e-incidente` | cópia de segurança, restauração, monitoramento, roteiro de incidente | todos que guardam dado | 4, 7 | VAULT, SHIELD | — |
| `bibliotecas` | instalar, atualizar ou copiar código de terceiros | todos | 2, 3, 7 | BACK | — |
| `armadilhas-de-codigo-feito-por-ia` | sempre, uma vez por camada: os erros que código gerado repete | todos | 3, 4, 5, 6 | todos os Construtores | todos |
| `aplicativo-e-programa-local` | arquivo local, permissão pedida ao sistema ou declarada no manifesto, atualização do próprio programa, troca entre processos, rede do aplicativo, dado mandado ao serviço, exportação de arquivos | celular, computador, terminal, extensão | 3, 4, 5, 6 | dono do território | — |
| `metodo-de-auditoria` | auditar: ordem das passadas, formato do achado, gravidade | todos | 6 | só quem audita | — |

A coluna "Assunto do manifesto" liga a ficha aos valores de `assuntos_de_seguranca` do manifesto da funcionalidade (Camada 5): o CRONOS os declara, e o brief aponta as fichas de cada valor declarado.

Quem audita lê `metodo-de-auditoria` primeiro; depois audita em passadas, um assunto por vez: lê a ficha e o fundo do assunto, percorre o código com eles e só então abre o próximo. Quem audita nunca corrige.
