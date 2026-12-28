# Filas, mensagens e tempo real

**Vale para:** filas, tarefas agendadas, mensagens entre serviços, tempo real e avisos de outros sistemas (webhooks). **Não se aplica quando:** tudo acontece dentro do próprio pedido, num só programa.

## Nunca pode faltar
1. Quem mandou é conferido antes de qualquer efeito: assinatura sobre os bytes recebidos, ou identidade do produtor autenticada. "É interno" não é autenticação.
2. Processar duas vezes a mesma mensagem não muda o resultado. As filas costumam entregar "pelo menos uma vez" (at-least-once).
3. A mensagem carrega o dono; quem processa confere no banco se o objeto é dele e a permissão ainda vale.
4. Canal de tempo real autentica na abertura, autoriza cada inscrição ou sala e cada publicação (ouvir não é escrever), e só entrega ao dono.
5. Mensagem envenenada (poison message) tem de 3 a 5 tentativas e vai para a fila de rejeitadas (dead-letter queue, DLQ), com alerta.
6. Teste e produção não compartilham fila, tópico, chave nem banco.

## Como construir
- Mande identificadores, não objetos inteiros; nada de senha, documento ou cartão.
- Chave de idempotência (idempotency key) derivada do fato (dono + operação + objeto), igual em toda tentativa; grave-a com unicidade na mesma transação do efeito.
- Ao cobrar ou enviar, repasse chave estável.
- Confirme a mensagem (ack) só depois de gravar o resultado.
- Gravar no banco e publicar: use caixa de saída (outbox), gravada junto e publicada depois.
- Confira versão ou sequência para que estado antigo não sobrescreva o novo.
- Repetição com espera crescente e variação aleatória; prazo de invisibilidade de pelo menos 2 vezes o processamento mais lento (P99).
- Canal: somente cifrado; confira a origem (Origin) quando a sessão usa cookie; limite tamanho, frequência e conexões; derrube conexões mortas; ao reconectar, autentique e autorize outra vez; encerre ao revogar o acesso ou ao vencer a credencial sem renovação.
- Destino de aviso cadastrado: recuse rede interna, não siga redirecionamento, assine o envio com HMAC-SHA256 e segredo aleatório de 32 bytes ou mais, um por destino.

## Como provar
Escreva antes; reprova sem a proteção, passa com ela.
- Entregue a mesma mensagem três vezes e em paralelo: um efeito.
- Interrompa o processo entre o efeito e a confirmação; reprocesse: nada duplica.
- Mensagem com dono A e objeto de B: recusada.
- Mensagem quebrada seguida de uma válida: a primeira vai para as rejeitadas, a segunda é processada.
- Usuário A pede a sala de B, ou abre canal sem sessão: recusado.
- Revogue o acesso com o canal aberto: param os dados.
- Aviso sem assinatura ou alterado: recusado.

## Erros comuns
- Confiar no campo "cliente" do corpo, diferente do que foi autorizado no envelope.
- Gerar identificador novo a cada tentativa.
- Autorizar só a entrada no canal, nunca os itens seguintes.
- Achar que a regra de origem cruzada (CORS) protege o canal.
- Reprocessar rejeitadas sem idempotência.
- Tarefa agendada rodando uma vez em cada cópia do servidor.
