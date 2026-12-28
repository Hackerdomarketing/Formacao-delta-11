# Entrada do usuário e sessão

**Vale para:** produtos com conta, senha, sessão, token, chave de acesso ou login de terceiros, inclusive aplicativo de computador, celular e terminal. **Não se aplica quando:** ninguém se identifica e não há credencial.

## Nunca pode faltar
1. Use serviço ou biblioteca de autenticação consagrados; nunca login inventado.
2. Senha guardada só com função lenta e sal único (Argon2id, bcrypt ou scrypt), algoritmo e custo gravados; custo antigo, regravado no login.
3. Token assinado só vale após conferir assinatura, com algoritmo e chave fixados no servidor, emissor, destinatário, `exp` e `nbf`.
4. Sessão expira, é trocada no login e em elevação de poder, e morre na saída, troca de senha, bloqueio e exclusão.
5. Token de recuperação, convite e código: aleatório forte, curto, de uso único, preso à conta e à ação.
6. Limite de tentativas em login, códigos, recuperação e cadastro, por conta e origem, em todas as rotas, sem trancar o dono.

## Como construir
- No navegador, sessão em cookie `HttpOnly`, `Secure` e `SameSite`. Em programa local, no cofre do sistema, nunca em arquivo comum.
- Token de acesso de 15 a 60 minutos; renovação rotativa, até 7 dias; reuso revoga a família.
- Identidade de terceiros: retorno exato e pré-cadastrado, `state` preso à sessão, prova de posse do código (PKCE), só o escopo usado, identificar por emissor e identificador, nunca só por e-mail.
- Segundo fator: prefira chave de acesso (passkey) a código por aplicativo, e este a SMS; obrigatório para administradores e nas contas do dono em hospedagem, repositório, domínio e pagamento.
- Saída sem conexão: apague o acesso local e guarde no cofre só o que encerra a sessão. No navegador, sem cofre, grave só a marca "saída pendente", que esconde a conta. Voltou a rede: primeiro, repita o pedido até o servidor confirmar ou responder "sessão inválida".
- Trocar senha, e-mail ou fator, ver chave, mover dinheiro ou trocar conta de recebimento: autenticação de até 5 minutos.
- Recuse senha de lista pública de vazamentos.
- Entrada de aparelho novo: avise o dono, com botão para encerrar sessões.
- Pedido forjado: proteção da ferramenta primeiro; `Origin` ausente, `null` ou fora da lista, recusado; `SameSite` é só reforço.
- Credenciais e tokens fora de endereços e registros; mensagem igual para "conta não existe" e "senha errada".

## Como provar
Teste antes: reprova sem a proteção, passa com ela.
- Token vencido, sem assinatura, com outro algoritmo ou de outro serviço: recusado.
- Token de recuperação reusado, vencido ou anterior a um novo pedido: recusado.
- Tentativas além do limite, inclusive alternando rotas: bloqueadas.
- Retorno de login sem `state` ou com destino externo: recusado.
- Saída, troca de senha e saída sem rede: sessão e renovação antigas recusadas.

## Erros comuns
- Decodificar o token sem verificar.
- Segundo fator conferido na tela e pulado chamando o servidor direto.
- Endereço de recuperação montado com cabeçalhos do visitante.
- Verificação "sou humano" conferida só no aparelho.
