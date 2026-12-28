# Notificações e e-mail — arquivo fundo de auditoria

## O que procurar no código

**Quem recebe e o que se envia**
- Destinatário, cópia, remetente, assunto, modelo ou corpo vindos do pedido: o sistema vira retransmissor de golpes com o seu domínio.
- Tópico geral ou condição ampla com conteúdo pessoal; registro de aparelho aceito sem prender ao usuário da sessão; aparelho que continua vinculado após sair ou trocar de conta.
- Registro de aparelho sem data da última atualização, ou parado há mais de 60 dias e ainda recebendo avisos da conta.
- Notificação silenciosa (a que o usuário não vê) sem limite por aparelho: o sistema do celular passa a cortar os avisos do aplicativo.
- Lista de destinatários escolhida pelo pedido, sem teto de alcance nem deduplicação; correntes de aviso que disparam outros avisos (laço).
- Cruza arquivos: a rota confere o dono, mas a tarefa de fundo recalcula os destinatários por critério mais largo.
- Texto do usuário dentro de marcação sem escapar; quebra de linha chegando a assunto, nome ou endereço (injeção de cabeçalho); link ou imagem montados com texto livre.

**Abuso do envio**
- Código de acesso, redefinição, reenvio, convite, contato e cadastro sem limite, ou com limite só na tela, em memória de uma cópia ou por endereço de rede forjável.
- Limite contado por rota, e não somado por quem pede, por destinatário e por tipo: o mesmo endereço recebe convites por caminhos diferentes.
- Limite de código acima do número de partida (3 envios por telefone ou e-mail a cada 10 minutos, além do teto total) sem motivo escrito.
- Mensagem de texto sem verificação humana, bloqueio por país e controle de velocidade: fraude de disparo para números que rendem ao golpista (SMS pumping), com custo real.
- Código por SMS gerado e conferido pelo próprio produto, quando um serviço de verificação do fornecedor já gera, limita, confere e barra números de fraude.
- Sem teto de gasto por conta e global cobrindo também repetições.
- Resposta ou tempo diferentes para endereço cadastrado e não cadastrado.

**Links de ação**
- Código previsível, sem vencimento, reutilizável ou guardado em claro; consumo em dois passos (permite corrida); válido para outra ação ou conta; continua válido após trocar senha ou e-mail; endereço base tirado do cabeçalho do pedido; ação executada na simples abertura; código em registros, ferramentas de análise ou repassado a terceiros pela página de destino.

**Conteúdo exposto**
- Dado de saúde, financeiro, documento, senha ou código de outra finalidade no texto que aparece na tela bloqueada, no assunto ou nos registros. Para dentro do aviso mande só o identificador; o aplicativo busca o detalhe autenticado.
- Clientes postos num grupo de conversa ou num e-mail com todos em cópia aberta: cada membro leva o telefone ou o endereço dos outros.
- Registro de envios ausente, ou que guarda o texto e o código; o certo é pessoa, modelo, canal, quem disparou, hora e resposta do fornecedor.

**Chaves e retornos**
- Chave do serviço de envio no código da tela, aplicativo distribuído, repositório ou registros. Credencial ou sessão de número de mensagens copiável: quem a tem envia em seu nome e lê conversas.
- Aviso de entrega, devolução ou denúncia recebido sem assinatura: alguém suprime ou reativa endereços. Valide sobre os bytes crus e deduplique (provedores reenviam por horas).
- Ação sensível disparada porque "chegou uma mensagem" ou comprovante, sem confirmar na fonte.
- E-mail recebido que dispara ação: remetente, cabeçalhos e corpo são de quem manda; confiar só no `Authentication-Results` posto pelo próprio servidor de entrada, limitar tamanho e nunca responder a endereço tirado da mensagem.

**Só se o produto recebe avisos do WhatsApp oficial** (conferido em 26/12/2026 na documentação da Meta; confira na documentação oficial)
- Cadastro (GET): conferir `hub.mode=subscribe` e `hub.verify_token` em tempo constante e devolver só `hub.challenge`; o `verify_token` é sorteado e nunca é o App Secret.
- Cada aviso (POST): `X-Hub-Signature-256` deve ser `sha256=` mais HMAC-SHA256 do corpo cru com o App Secret, comparado em tempo constante; sem assinatura conferida, recusar.
- Um pedido traz até 1000 itens, repetidos ou fora de ordem: tratar um a um, sem repetir, por `messages[].id` e `statuses[].id`.
- Responder 200 depois de guardar; a Meta reenvia por até 7 dias e depois descarta, sem histórico para consultar. Lista de endereços ou certificado dos dois lados é camada a mais, nunca substituta.

**Só se o produto usa WhatsApp por via não oficial** (conferido em 26/12/2026 na documentação de cada fornecedor; confira na documentação oficial)
- Z-API: identificador e token da instância vão no endereço; manter só no servidor e fora dos registros, e ativar o `Client-Token`, que nasce desligado.
- Evolution: trocar o `AUTHENTICATION_API_KEY` de exemplo da documentação por um valor longo e aleatório; `CORS_ORIGIN` no domínio do dono; `AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES=false`; painel fora da internet aberta.
- Arquivos de sessão da conta (`creds.json`, `auth_info*`, `.wwebjs_auth`): fora do git, do contêiner e de cópia sem cifra.
- Aviso recebido dessas vias não traz assinatura: segredo aleatório longo no caminho do endereço, conferir o identificador da instância e confirmar na fonte antes de liberar qualquer coisa.
- O número pode ser banido sem aviso: número reserva, contatos guardados fora do aparelho com consentimento, caminho escrito para a via oficial e segundo canal.

**Domínio** (estático; o publicado de fato precisa de confirmação humana)
- SPF ausente, permitindo todos (`+all`), dois registros, ou mais de 10 consultas encadeadas.
- Registros TXT de verificação antigos e `include:` do SPF de serviços que o produto não usa mais: retirar.
- DKIM ausente, chave abaixo de 1024 bits ou algoritmo antigo (SHA-1); sem rotação.
- DMARC ausente, parado em `p=none`, sem endereço de relatório; subdomínios sem política (`sp=`).
- DMARC: meta nossa de ir de `none` a `quarantine` e `reject` em até 90 dias; `sp=reject` em subdomínio que não envia, `np=reject` para nome inexistente.
- DMARC com `pct=`, `rf` ou `ri`, retirados pela RFC 9989 (maio de 2026); para ensaiar use `t=y`, que aplica um nível abaixo. Conferido em 26/12/2026; confira na documentação oficial.
- Domínio que não recebe nem envia sem registro que declare isso e recuse envio.
- Nome de subdomínio apontando para serviço apagado: terceiro assume.
- Servidor próprio de correio que retransmite para qualquer um.
- STARTTLS em e-mail ou banco aceito "se possível": exigir a cifra, descartar o que chegou antes dela e prender a sessão retomada à identidade conferida.
- Remetente em grande volume sem autenticação alinhada e descadastro em um clique: os grandes provedores mandam para o lixo ou recusam.
- Envio em nome do domínio do cliente sem ele ter delegado SPF e DKIM antes: a mensagem parece falsificada e é recusada.
- Produto que encaminha mensagens ou mantém lista de discussão sem ARC, que guarda o resultado da conferência original.

**Só se o domínio recebe e-mail sensível**
- Sem MTA-STS (`_mta-sts` com `v=STSv1; id=…` e política em `https://mta-sts.dominio/.well-known/mta-sts.txt`) e sem `_smtp._tls` (`v=TLSRPTv1; rua=…`).

**Volume e reputação** (conferido em 26/12/2026 nas páginas do Google, do Yahoo e da Microsoft; confira na documentação oficial)
- A partir de 5.000 mensagens por dia ao Gmail (desde 01/02/2024) ou ao Outlook (desde 05/05/2025): SPF e DKIM passando, DMARC alinhado, nome direto e reverso batendo, TLS.
- Cancelamento atendido em até 48 horas (Google) ou 2 dias (Yahoo); fora disso, lixo, e no Outlook a recusa `550 5.7.515`.
- Denúncia de lixo com meta abaixo de 0,10% e nunca 0,30%; devolução abaixo de 2% (regra de bolso); passou, parar a divulgação.
- Endereço ou domínio novo disparando volume grande no primeiro dia: começar pequeno e aumentar aos poucos.
- Ninguém acompanha a reputação do domínio nos painéis dos grandes provedores (ex.: Postmaster Tools do Google, SNDS da Microsoft).
- Envio não cadastrado nos canais de denúncia (ex.: Complaint Feedback Loop do Yahoo, JMRP da Microsoft); o Gmail só dá números somados, então a supressão depende do cancelamento em um clique.

**Regras de contato**
- Envio sem consentimento registrado (quem, quando, texto aceito); pedido de parar ignorado; descadastro que exige login; divulgação no mesmo canal do transacional.
- Inscrição em lista aceita sem o clique no link mandado ao próprio e-mail; sem data, endereço de internet e página de origem guardados.
- Divulgação sem `List-Unsubscribe` com endereço HTTPS e `List-Unsubscribe-Post: List-Unsubscribe=One-Click` (RFC 8058), cobertos pela assinatura DKIM; ou um GET que já cancela.
- Canais de conversa oficiais exigem consentimento e modelo aprovado fora da janela de resposta; vias não oficiais arriscam banimento do número.
- SMS a outro país sem registrar o remetente como lá se exige (ex.: 10DLC nos EUA, TRAI na Índia); conferido em 26/12/2026, confira na documentação oficial.
- Produto que liga para pessoas sem fornecedor de voz que autentique a chamada onde o país exige (ex.: STIR/SHAKEN nos EUA); conferido em 26/12/2026, confira na documentação oficial.
- Envio real fora da produção: o código não confere o ambiente antes de mandar e-mail, mensagem ou aviso à equipe; fora da produção, só registra ou usa caixa simulada marcada `[TESTE]`.

## Como atacar com o produto ligado

Só em cópia local ou de teste, com serviço de envio simulado e caixas suas.
1. Capture um pedido de envio e acrescente destinatário, cópia, remetente e modelo; repita com lista e com vírgulas no endereço.
2. Ponha `"><img src=x>` e quebras de linha em nome, assunto e mensagem; leia a mensagem bruta gerada.
3. Dispare cem redefinições e códigos, variando maiúsculas, espaços, apelidos no endereço e cabeçalho de origem; conte envios.
4. Peça redefinição de conta existente e inexistente; compare resposta e tempo.
5. Peça o link com cabeçalho de host falso e veja o endereço enviado.
6. Use o link duas vezes, em paralelo, vencido, depois de pedir outro e depois de trocar a senha; use o código de uma ação em outra.
7. Como A, registre um aparelho no nome de B; dispare evento de B.
8. Envie aviso de devolução forjado para o endereço de teste de B.
9. Leia o texto que chegaria à tela bloqueada e os registros do envio.
10. Mande convite, código e aviso ao mesmo endereço por rotas diferentes; o teto somado deve barrar.
11. Abra com GET o endereço de cancelamento em um clique; a pessoa não pode sair da lista.
12. Mande ao endereço de avisos de mensagens um "paguei" ou "SAIR" sem assinatura, ou com assinatura errada; nada pode mudar.
13. Mande e-mail com remetente forjado e um `Authentication-Results` falso já no cabeçalho; nenhuma ação pode disparar.

## Alarmes falsos comuns
- Convite a endereço digitado pelo usuário é função legítima: exija autenticação, modelo fixo e limite.
- Chave pública de notificação no aplicativo é pública por desenho; a administrativa não.
- Recusa parcial no SPF pode ser suficiente quando o DMARC já recusa; avalie o conjunto.
- Registro de domínio pode existir só no painel do provedor: ausência no repositório é "precisa confirmar".
- Projeto que não envia e-mail não precisa de DKIM, mas o domínio ainda deve recusar falsificação.
- Aviso com nome e número do pedido não é, sozinho, vazamento.
- Retransmissão é responsabilidade do provedor quando o correio é hospedado por terceiro.
- Os códigos 403 e 401 na recusa do aviso do WhatsApp são escolha do produto; a Meta só pede resposta diferente de 200.

## Gravidade
- **Crítico:** tomar contas, alcançar terceiros livremente ou gastar sem teto. Ex.: chave de envio pública; destinatário e corpo livres sem login; link de senha previsível ou com host controlável; disparo de SMS sem limite; dado sensível de um usuário entregue a outro; aviso do WhatsApp aceito sem conferir a assinatura; chave de exemplo da documentação em uso.
- **Alto:** abuso ou exposição com condição. Ex.: sem limite em redefinição; link reutilizável; SPF, DKIM ou DMARC ausentes; dado sensível na tela bloqueada; aviso de retorno sem assinatura; divulgação sem descadastro; arquivo de sessão de mensagens no repositório; ação disparada por e-mail recebido sem conferência.
- **Médio:** reputação e privacidade limitadas. Ex.: mesmo domínio para divulgação e transacional; DMARC sem relatório; contas reveladas pela resposta; endereços devolvidos ainda recebendo; clientes expostos em grupo; inscrição sem confirmação; STARTTLS opcional; sem MTA-STS em domínio que recebe dado sensível.
- **Baixo:** higiene. Ex.: variável não preenchida no texto; aviso de teste em produção; sem registro de auditoria de envios; registros antigos de verificação; aparelho parado ainda registrado; sem ARC em encaminhamento.
