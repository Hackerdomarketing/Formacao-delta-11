# Entrada do usuário e sessão — arquivo fundo de auditoria

## O que procurar no código

Siga cada credencial e desafio por: emissão, guarda, transmissão, consumo, renovação e revogação. Compare os caminhos normal, de erro, nova tentativa, migração, legado e troca de conta. A política real é a do caminho mais fraco.

**Autenticação caseira.** Comparação de senha ou segredo com igualdade comum (vaza pelo tempo); resumo rápido de senha; assinatura de token escrita à mão; segredo fixo no código. Senha comparada dentro da consulta ao banco (`WHERE senha = ?`): busque a conta pelo identificador e confira o resumo com a função da biblioteca.

**Senha na consulta.** A senha nunca entra como condição da busca no banco: busque a conta pelo identificador e compare com a função da biblioteca (`bcrypt.compare`, `argon2.verify`).

**Verificação de token.** Para o formato de token assinado em JSON (JSON Web Token, JWT): decodificar sem verificar; algoritmo escolhido pelo próprio token, inclusive `none`; campos que escolhem chave (`kid`, `jku`, `x5u`) tratados como confiáveis; falta de validade, emissor ou destinatário. Token cujo `nbf` (não vale antes de) ainda não chegou também é recusado. Em assertiva de identidade em XML, a linguagem de marcação extensível (Security Assertion Markup Language, SAML): o elemento assinado precisa ser o elemento usado. Objeto assinado relido ou reinterpretado depois da verificação.

**Sessão.** Identificador não trocado após login, troca de conta, segundo fator ou personificação (fixação de sessão); sobrevive a saída, troca de senha, revogação e bloqueio; cópias em cache, conexões permanentes e rotas alternativas. Cookie com identidade ou papel sem marca de integridade. Resultado de autenticação em cache com chave parcial.

No painel administrativo, a sessão dura menos que a comum e cai com 15 a 30 minutos sem uso; confira o prazo no servidor.

**Saída sem conexão.** O programa apaga o acesso local, ignora a falha do pedido e a sessão continua viva no servidor. Procure o erro de rede engolido. O certo, no programa com cofre: pendência guardada nele, usada só para encerrar. No navegador, sem cofre: só a marca "saída pendente", sem credencial, que esconde a conta; o cookie `HttpOnly` continua lá e serve ao pedido de encerrar. Credencial copiada para `localStorage` para esse fim é falha. Nos dois, com a rede de volta, o pedido vem antes de qualquer outro e se repete até o servidor confirmar ou responder "sessão inválida", mesmo depois de reiniciar ou entrar com outra conta.

**Renovação.** Token reutilizável; rotação não atômica; reuso não revoga a família; resumo armazenado aceito como prova.

**Token preso a quem o recebeu** (só se o produto usa DPoP ou certificado). A prova confere chave ligada ao token, método, endereço, frescor e identificador único; nenhuma rota aceita o token sem prova.

**Cobertura.** Rotas fora do grupo autenticado, portas de administração e diagnóstico, lista de caminhos públicos comparada por prefixo, sobrescrita de método do pedido depois da política.

**Falsificação de pedido entre sites** (cross-site request forgery, CSRF): ação que muda estado aceita com credencial automática (cookie, autenticação básica, certificado) sem token preso à sessão nem conferência exata de origem. Verifique mudança via leitura (`GET`), token ausente ou vazio aceito, corpo de formulário aceito onde se esperava só JSON, subdomínio vizinho, e login ou vínculo forçado antes de existir sessão.

Ordem de defesa: proteção nativa da ferramenta, conferindo na documentação da versão o que ela cobre; depois token por sessão ou double-submit assinado com a sessão; `Sec-Fetch-Site` e `Origin`; `SameSite` explícito; nada muda estado em `GET`. Double-submit sem assinatura é falha: um subdomínio irmão grava o cookie e fornece os dois valores. O token vai em cabeçalho ou corpo, nunca no endereço, onde vaza por histórico, registros e `Referer`. `Origin` ausente ou `null` é recusado em toda rota que muda estado; fora da lista exata, 403. `SameSite` é reforço: `Lax` envia o cookie em navegação `GET` de topo, e o limite é o site, não a origem, então subdomínio irmão passa. Conferido em 2026-12-26: Django confere token e `Origin` em todo método que não é `GET`, `HEAD`, `OPTIONS` ou `TRACE`; Laravel, na documentação da versão em preparo, confere `Sec-Fetch-Site` antes do token, só em HTTPS; Server Actions do Next.js aceitam só `POST` e comparam `Origin` com `Host`, e atrás de intermediário pedem `serverActions.allowedOrigins`; mesmo assim cada ação confere login e permissão. Confira na documentação oficial.

**Identidade de terceiros** (protocolos OAuth e OpenID Connect). Retorno por prefixo ou coringa; `state` e `nonce` ausentes; sem prova de posse do código (Proof Key for Code Exchange, PKCE); mistura de provedores; rota móvel, de nova tentativa ou de vínculo com conferência menor. Escopo coringa ou maior que o usado no consentimento; em API própria, rota que não confere o escopo do token.

**Fatores e transições.** Cadastrar, trocar ou remover segundo fator sem autenticação recente; elevação presa à sessão errada ou reaproveitada em outra ação; chave de acesso sem conferir desafio, origem, assinatura e dono; códigos de reserva, suporte e migração de aparelho mais fracos que o login; aparelho confiável provado só por identificador que o cliente declara. No atestado de aparelho, confira emissor, desafio dado pelo servidor, posse da chave e vínculo com sessão e conta; revogue na troca de aparelho. Versão, local e estado informados pelo cliente são entrada, não prova. Ação sensível sem autenticação recente: além de senha, e-mail e fator, criar ou ver chave de API, transferir valor e mudar conta de recebimento; recente é até 5 minutos. Entrada de aparelho novo ou fora do normal sem aviso ao dono nem pedido de segundo fator. Contas do dono nos fornecedores (hospedagem, repositório, domínio, banco, e-mail, pagamento) sem segundo fator e sem códigos de reserva guardados.

**Vínculo e recuperação.** Vincular e-mail, telefone ou conta externa sem provar posse; desvincular e revincular; convite com destinatário ou papel vindo do pedido; endereço de recuperação montado com cabeçalhos do visitante; tokens antigos não invalidados. Desenhe a conta antes e depois de cada recuperação e vínculo: cada seta nomeia a pessoa atual, a prova da nova identidade, a garantia exigida, o vínculo do retorno e o que é revogado; seta sem um desses é suspeita a provar.

**Ciclo da conta.** Desativar ou apagar precisa revogar senhas, chaves, fatores, aparelhos, sessões e vínculos; e-mail liberado não pode apontar para credencial velha.

**Senha em todos os caminhos.** Cadastro, troca, redefinição administrativa, importação e migração aplicam a mesma política e normalização; troca exige senha atual; nada de senha padrão ou vazia. Algoritmo e custo gravados junto do resumo; no login certo, custo abaixo do atual é regravado, e nenhum formato rápido antigo (MD5, SHA1) segue aceito como reserva. Cadastro e troca recusam senha de lista pública de vazamentos.

**Chaves de acesso e certificados.** Chave com alcance maior que o registrado; chave secreta no pacote do cliente, endereço ou registro; identidade por certificado lida de cabeçalho que qualquer um envia; falha de certificado que cai para anônimo.

**Identificadores.** Maiúsculas e forma de caracteres (Unicode) normalizadas de um jeito no cadastro e de outro na busca.

**Limites de tentativa.** Três camadas, em 15 minutos: limite duro por conta mais endereço de rede (5); por endereço (30); só por conta (20), que atrasa, pede desafio e avisa o dono, mas nunca tranca. Conta normalizada (sem espaços, minúsculas); o dono sempre tem saída por recuperação ou código por e-mail. Bloqueio que deixa um estranho travar o dono é falha. Verificação "sou humano" conferida só no aparelho também é falha.

**Tipo e versão do pedido.** Validador, autorização e tratador usam o mesmo leitor, esquema e versão; tipo ou versão ausente, repetido ou desconhecido é recusado, nunca cai na versão antiga.

**Escolha do método de autenticação na conexão.** O servidor escolhe da lista dele, com força mínima, e recusa anônimo ou mais fraco; o cliente confere a prova do servidor antes de mandar a credencial.

**Migração do login caseiro para serviço pronto.** Por fases: trazer os resumos de senha já feitos, manter os dois por 1 a 2 semanas e apagar o antigo quando o uso chegar a zero; login antigo esquecido e aberto é falha.

**Programa local com conta** (computador, celular, terminal). Credencial no cofre do sistema, nunca em arquivo comum ou variável visível; saída apaga o cofre e encerra no servidor.

**Só se o produto usa SAML.** Nenhum caminho aceita resposta sem assinatura; leitor de XML seguro; prazo, audiência e destinatário conferidos; resposta presa ao pedido que a abriu; uso único.

**Só se o produto é um aparelho.** Credencial inicial única por aparelho, de uso único, nunca derivada do número de série; restauração de fábrica apaga chaves e vínculos; transferência revoga o dono anterior na mesma transação.

## Como atacar com o produto ligado
Só em cópia local, com contas de teste.
1. Entre e copie sessão e renovação; saia; reutilize. Repita após troca de senha e bloqueio, e com a saída feita sem rede, depois de reconectar.
2. Fixe um identificador antes do login e veja se continua.
3. Altere o conteúdo do token, retire a assinatura, mude o algoritmo, use um vencido.
4. Use a renovação antiga depois da nova; envie duas ao mesmo tempo.
5. Peça duas recuperações: use a primeira, a segunda duas vezes, a de A na conta B.
6. Pare após o primeiro fator e chame a interface de programação direto.
7. Exceda tentativas alternando rotas, maiúsculas do e-mail e novos desafios; envie várias tentativas num pedido em lote.
8. Envie ação de mudança a partir de outra origem local.
9. Altere destino de retorno e `state`.
10. Compare mensagens e tempos para conta existente e inexistente.
11. Mande `{"$ne": null}` ou objeto no campo senha: recusado.
12. Mande cookie e campo contra pedido forjado iguais e inventados; mande `Origin` `null` e ausente: recusados.
13. Com sessão mais velha que 5 minutos, chame direto a rota de ver chave, transferir e trocar conta de recebimento: pede nova autenticação. Deixe o painel parado: a sessão cai.
14. Use token de leitura em rota de escrita; token com `nbf` futuro: recusados.
15. Entre com conta de custo antigo: o registro muda e o antigo some. Cadastre senha de lista de vazamento: recusada.
16. Entre de aparelho novo: o dono é avisado. Copie o identificador de aparelho confiável para outro e repita atestado antigo: recusados.
17. Mande o corpo com outro tipo, sem tipo e com versão inexistente: recusado.
18. Só se usa SAML: resposta sem assinatura, vencida, de outra audiência e repetida, recusadas. Só se usa DPoP: token sem prova, com prova repetida e de outro endereço, recusados. Só se é aparelho: cadastrar com número de série adivinhado e usar a conta do dono anterior depois da venda, recusados.

## Alarmes falsos comuns
- Marca de cookie ausente sem caminho real de roubo ou troca: é reforço, não falha.
- CSRF onde a credencial é enviada manualmente em cabeçalho, ou em rota só de leitura.
- Chave publicável chamada de "chave": confirme o poder que dá.
- Saber que uma conta existe, quando o produto já expõe isso publicamente.
- Padrões da biblioteca que já protegem: confirme versão e configuração.
- Controle feito por intermediário ou provedor fora do repositório: marque "precisa validar".

## Gravidade
- **Crítico:** tomar conta alheia ou entrar sem credencial (token sem verificação, recuperação previsível, senha em texto puro).
- **Alto:** sessão sem expiração ou revogação; sem limite de tentativas; administrador sem segundo fator; renovação reutilizável; CSRF em troca de senha ou pagamento.
- **Médio:** token de sessão legível por script; sem autenticação recente em ação sensível; só mensagem de texto como segundo fator em conta crítica.
- **Baixo:** endurecimento sem caminho de ataque, como mensagem que revela pouco.
