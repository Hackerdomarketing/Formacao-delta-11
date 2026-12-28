# Controle de acesso

**Vale para:** todo software em que pessoas, programas ou automações têm poderes diferentes: servidor, site, aplicativo, extensão, ferramenta interna. **Não se aplica quando:** o programa roda só no aparelho de uma pessoa, sem servidor, contas nem dados de terceiros.

## Nunca pode faltar
1. O servidor (o lado que o usuário não controla) confere identidade e permissão em **toda** ação, para **aquele** objeto. Quem entrou não está autorizado por isso. Sem regra explícita que permita, nega.
2. Dono, papel, cliente, preço e plano vêm da sessão ou do banco, nunca do pedido.
3. Cada papel só escreve e lê os campos de uma lista permitida; o corpo do pedido nunca é gravado inteiro.
4. Toda rota do painel administrativo confere a permissão no servidor; o login administrativo exige segundo fator.
5. Chave de ligar e desligar funcionalidade (feature flag) só decide o que aparece; o servidor refaz a conferência.
6. Retirar o poder (saída, rebaixamento, cancelamento, bloqueio) encerra sessões, chaves, convites, caches e tarefas que o carregam.

## Como construir
- Escreva a matriz papel × ação × objeto antes do código.
- Centralize a decisão numa função única, chamada por tela, interface de programação, todo resolvedor de GraphQL, tarefa em segundo plano, importação, exportação e ação em lote (item por item).
- Erro, tempo esgotado ou dado ausente na conferência: negue.
- Poder dado: registre quem deu, para quem, escopo e validade. Poder usado: confira o estado atual. Poder retirado: invalide todas as cópias.
- Primeiro administrador: "ainda não configurado" e a criação da conta numa única gravação atômica; depois, a rota fecha em todos os caminhos.
- Fluxo em etapas: o servidor guarda a etapa e recusa chamada fora de ordem ou repetida.
- "Entrar como outro usuário": só leitura, com motivo, prazo, aviso visível e registro do ator real e do representado.
- Ação em massa ou destrutiva: pede confirmação e nova autenticação.
- Registro que a aplicação só acrescenta: ação administrativa, mudança de chave, tarefa disparada pelo painel, consulta a dado de cliente e acesso negado.
- Chave de funcionalidade: padrão desligado; há desligamento de emergência.

## Como provar
Escreva antes da proteção; o teste reprova sem ela e passa com ela.
- Usuário A lê, altera e apaga o objeto de B trocando o identificador: recusado, com resposta "não encontrado".
- Usuário comum chama cada ação administrativa diretamente: recusado.
- Envio de `papel=administrador` junto da edição do perfil: campo não muda.
- Chave desligada ou plano sem o recurso, chamada direta: recusada.
- Retire o papel e repita com a sessão e a chave antigas: recusadas.
- Gere a lista de rotas e reprove qualquer uma sem caso na matriz.

## Erros comuns
- Confiar em identificador difícil de adivinhar no lugar da conferência de dono.
- Caminho irmão (versão antiga, lote, exportação) com conferência mais fraca.
- Conferir um objeto e não o segundo citado no pedido (pasta de destino, anexo).
- Conta administrativa compartilhada.
