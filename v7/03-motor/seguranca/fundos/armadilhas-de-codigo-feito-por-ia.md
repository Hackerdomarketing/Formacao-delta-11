# Armadilhas de código feito por inteligência artificial — arquivo fundo de auditoria

## O que procurar no código

**Confiança no lado errado.** Sinal: `if` de papel ou plano só na interface; rota que recebe `userId`, preço, total ou papel do pedido; atualização que copia o corpo inteiro para o registro (atribuição em massa, mass assignment). Cruza arquivos: a tela esconde o botão e o manipulador não confere. Compare rotas irmãs, em lote, de exportação e antigas.

**Banco aberto.** Sinal: tabela sem segurança por linha (row level security), política com condição sempre verdadeira, chave administrativa em código de cliente, política de leitura sem a de escrita. Procure migrações posteriores que criam tabela e esquecem a política.

**Segredos.** Sinal: chaves literais, valor reserva (`SEGREDO || "dev"`), variável com prefixo público, mapas de código-fonte publicados, segredo em registro, teste, exemplo ou histórico. Nunca copie o valor: mascare.

**Autenticação caseira.** Senha com hash rápido ou comparação `==`; token assinado com texto fixo, sem validade ou sem conferir o algoritmo; token de redefinição previsível, sem expiração ou reutilizável; login delegado sem `state` ou sem conferir o endereço de retorno; token guardado em armazenamento legível por script; sem limite de tentativas; troca de senha que mantém sessões. Referência: acesso de 15 a 60 minutos, renovação com rotação, até 7 dias, reuso revoga a sessão.

**Padrão de fábrica.** O padrão vale quando a configuração não o define; confira a versão no arquivo de trava. Procure: depuração ligada; chave padrão (permite forjar sessão); proteção contra requisição forjada (CSRF) desligada ou com rotas isentas; `Host` não conferido (link de redefinição aponta para o atacante); confiança em cabeçalhos `X-Forwarded-*` sem intermediário (proxy); auxiliar de origens (CORS) que libera tudo; painéis administrativos, de métricas e de banco expostos; corpo sem limite; sessão só em memória; pasta estática com fonte ou segredo; código de desenvolvimento publicado; diretiva de cabeçalho em bloco interno que apaga os de segurança; caminho normalizado de um jeito pelo intermediário e de outro pela aplicação.

**Funções sob demanda e filas.** Todo endereço publicado (padrão, prévia, versão) roda o mesmo código: prévia ligada a dado real é falha. Arquivo estático servido sem passar pela checagem. Proteção que, ao falhar, libera. Variável de módulo que vaza entre requisições. Cache com chave pelo endereço servindo resposta de um usuário a outro. Fila entrega mais de uma vez: consumidor sem idempotência (efeito único na repetição).

**Esteira de publicação.** Token com escopo amplo; código de contribuição externa com acesso a segredos.

**Caminho feliz.** `catch` vazio ou que devolve sucesso; verificação que, sem configuração, pula; tempo máximo ausente; dois pedidos simultâneos gastando o mesmo cupom ou saldo. Gravações que só valem juntas (conta e dono, débito e crédito) fora de uma transação única: force erro entre elas e releia o banco.

**Proteção desligada.** Procure `disable`, `skip`, `ignore`, `insecure`, `verify=false`, `allow_all`, checagem de certificado desligada, atalho por variável de ambiente ou cabeçalho de teste.

**Dependência inventada.** Nome parecido com pacote famoso, pacote recém-criado, sem repositório, com script de instalação. Um estudo de 2025 mediu pacotes inexistentes em ao menos 5,2% das sugestões de modelos comerciais e 21,7% de modelos abertos; atacantes registram esses nomes.

**Entrada e saída.** Consulta ou comando montado por concatenação; marcação (HTML) do usuário sem escape; redirecionamento aberto; requisição do servidor para endereço do usuário; upload sem conferência dos primeiros bytes, tamanho e recodificação, servido sem `nosniff` e `Content-Disposition`; resposta de modelo de linguagem usada como comando, consulta ou marcação.

**Custo.** Rota pública que chama modelo pago; laço de agente sem limite; nome do modelo fixo no código.

## Como atacar com o produto ligado

Só em cópia local, com dados e contas de teste, sem rede externa. Pare no menor efeito que prove.

1. Crie usuários A e B; com a sessão de A, chame cada rota com identificadores de B.
2. Reenvie pedidos mudando preço, papel e campos extras.
3. Chame o banco direto com a chave pública do cliente.
4. Envie pedido sem sessão, com sessão vencida e após a saída.
5. Envie origem e `Host` falsos e veja o que a resposta libera.
6. Force erro e leia a resposta: há rastro interno?
7. Dispare pedidos simultâneos no recurso limitado.
8. Repita o mesmo aviso de pagamento e envie um sem assinatura.
9. Repita a chamada paga contra um substituto local, contando chamadas.

## Alarmes falsos comuns

- Chave publicável por desenho (identificador de cliente): só é falha se as regras de acesso por trás forem fracas.
- Valor de exemplo que a produção recusa.
- Depuração ligada só em arquivo de desenvolvimento que não é publicado.
- Falta de segunda camada quando outro controle, com linha citada, dá a mesma garantia.
- Origem `*` sem credenciais em conteúdo público.
- Rota sem checagem local protegida por uma camada anterior: abra e confirme.
- Comentário "validado antes" não é prova, nem de falha nem de proteção.

## Gravidade

- **Crítico:** explorável agora por qualquer um, com perda de dinheiro, dados alheios, contas ou execução de código. Ex.: login caseiro forjável com dados reais; rota pública de modelo pago sem limite; chave administrativa no cliente.
- **Alto:** derruba um controle com condição simples. Ex.: A lê dados de B; redirecionamento aberto no login ou pagamento.
- **Médio:** alcance limitado ou condição difícil. Ex.: sem limite de tentativas quando há outra barreira.
- **Baixo:** endurecimento. Ex.: versão do servidor exposta.
- O que depende de painel ou configuração publicada: "validação humana", nomeando o fato que falta.
