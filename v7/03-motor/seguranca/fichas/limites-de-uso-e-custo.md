# Limites de uso e custo

**Vale para:** software que recebe dados de fora ou chama serviço pago por uso. **Não se aplica quando:** o programa só trata dados da própria pessoa, no aparelho dela, sem serviço pago nem recurso compartilhado.

## Nunca pode faltar
1. Tudo que entra tem teto de tamanho, quantidade e profundidade, conferido antes do trabalho caro, inclusive depois de descompactar.
2. Toda espera tem tempo máximo, e o cancelamento encerra o trabalho em banco, rede e tarefas filhas.
3. Serviço pago por uso (modelo de inteligência artificial, mensagens, armazenamento, processamento) tem teto por conta e global, aplicado **antes** da chamada e contando repetições.
4. Toda lista é paginada, com tamanho máximo imposto pelo servidor.
5. Limite de pedidos em toda rota, por usuário, chave da API e endereço de rede; mais apertado nas sensíveis (entrar, código, cupom, pagar, busca, exportar, enviar arquivo).
6. Filas, conexões, sessões, memória e disco têm máximo total e limpeza.

## Como construir
- Faça a tabela: entrada → custo → limite → quem limpa.
- Recuse cedo: autenticação e tamanho antes de interpretar, decifrar ou chamar fora.
- Contador de limite atômico e compartilhado entre as cópias do servidor; responda "muitos pedidos" (código 429) com tempo de espera.
- Endereço de rede vem só da fonte que a sua infraestrutura garante; o cabeçalho de encaminhamento enviado pelo cliente é falsificável.
- Atraso progressivo ou desafio em vez de travar a conta alheia.
- Na internet: borda contra inundação ligada, mais limite por conta.
- Leitura em massa: teto somado por pessoa entre lista, busca e exportação.
- Cota paga: reserve antes, registre o gasto uma vez, libere na falha.
- Repetição: um único responsável, número e tempo totais limitados, espera crescente com variação aleatória.
- Expressões regulares sem repetições aninhadas ou sobrepostas; limite o texto antes; prefira motor de tempo linear.
- Porta de entrada da interface de programação (API): formato validado, corpo limitado, origens permitidas em lista exata, erros sem detalhes internos.
- Alerta de gasto; prazo de retenção.

## Como provar
Escreva antes; reprova sem a proteção, passa com ela. Casos pequenos, serviço pago simulado, ambiente isolado.
- Corpo, arquivo e lista acima do teto: recusados.
- Arquivo pequeno que expande muito: interrompido no teto.
- Pedido de um milhão de itens por página: devolve o máximo.
- Pedido além do limite: recusado, mesmo trocando o endereço informado.
- Cota esgotada: o simulador não recebe chamada.
- Cliente desconecta: trabalho cancelado.
- Texto preparado contra a expressão regular: termina no prazo.

## Erros comuns
- Limitar o botão e não a rota.
- Contador por cópia do servidor.
- Limite por item sem limite total: dez mil itens pequenos passam.
- Caminho alternativo (versão antiga, lote, reserva após falha) sem os mesmos limites.
- Conferir o tamanho comprimido e ignorar o expandido.
- Confiar só no filtro de borda (firewall de aplicação, WAF): ele reduz ruído, não corrige o código.
- Achar que alerta interrompe gasto.
