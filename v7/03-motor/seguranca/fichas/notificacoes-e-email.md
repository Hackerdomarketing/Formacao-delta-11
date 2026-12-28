# Notificações e e-mail

**Vale para:** software que envia e-mail, mensagem de texto (SMS), notificação no aparelho (push), conversa ou aviso interno. **Não se aplica quando:** o produto não envia nada a ninguém.

## Nunca pode faltar
1. O servidor decide quem recebe, a partir do banco. Pedido de fora não escolhe destinatário, remetente, modelo nem endereço dos links livremente.
2. Todo gatilho de envio (código de acesso, redefinir senha, convite, contato) tem limite por destinatário, por quem pede, por tipo de mensagem, por origem e total, com teto de gasto; partida: 3 por destinatário em 10 minutos.
3. Link de ação é aleatório, vence, vale uma vez e serve só para aquela ação e pessoa.
4. Texto do usuário é escapado conforme o destino (página, texto, cabeçalho) e nunca cria cabeçalho nem destinatário.
5. Texto do aviso não leva dado pessoal sensível nem segredo: avise que há novidade e mostre o detalhe depois do login. Grupo ou cópia aberta expõe contatos: use lista de transmissão ou cópia oculta.
6. Chaves do serviço de envio ficam só no servidor; o domínio remetente tem SPF, DKIM e DMARC.

## Como construir
- Um único ponto de envio, com modelos fixos e variáveis conhecidas; falhe se faltar variável.
- Notificação no aparelho: apenas para os registros do próprio usuário; apague registro inválido e desvincule ao sair da conta.
- Link: guarde só o resumo criptográfico (hash) do código; o endereço base vem da configuração, nunca do cabeçalho do pedido; abrir o link não executa a ação, a pessoa confirma.
- Domínio:
  - **SPF** (Sender Policy Framework): registro que lista quem pode enviar pelo domínio; um só, terminando em recusa.
  - **DKIM** (DomainKeys Identified Mail): assinatura em cada mensagem, chave de 2048 bits.
  - **DMARC** (Domain-based Message Authentication, Reporting and Conformance): diz ao destino o que fazer quando as duas falham ou não batem com o remetente visível, e pede relatórios. Comece observando e avance até recusar.
- Separe transacional de divulgação.
- Divulgação: consentimento registrado, parada respeitada; no e-mail, inscrição só vale após clique no link enviado, e `List-Unsubscribe` com `List-Unsubscribe-Post: List-Unsubscribe=One-Click` cancela por POST sem login.
- Devolução ou denúncia suprime novos envios; queixa acima de 0,10% para a divulgação.
- Envio em fila, com chave que impede duplicar.
- Registre cada envio (pessoa, modelo, canal, quem disparou, hora, resposta do fornecedor), sem texto nem código.

## Como provar
Escreva antes; reprova sem a proteção, passa com ela. Use serviço de envio simulado.
- Pedido com destinatário ou cópia extra: ignorado.
- Cem pedidos de código para o mesmo endereço: poucos envios, resposta igual exista ou não a conta.
- Nome com marcação e quebra de linha: texto inerte, um destinatário.
- Link usado duas vezes, vencido ou de outra pessoa: recusado.
- Cabeçalho de host falso: link continua no domínio certo.
- Evento de um usuário: nenhum outro recebe.

## Erros comuns
- Bloquear a conta da vítima por excesso de pedidos feitos por terceiros.
- Antivírus gastar o link.
