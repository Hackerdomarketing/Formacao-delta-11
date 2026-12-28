# Armadilhas de código feito por inteligência artificial

**Vale para:** todo software escrito com ajuda de inteligência artificial. **Não se aplica quando:** nunca; cada item só se dispensa se o produto não tiver o recurso citado.

## Nunca pode faltar

1. Permissão e valor (preço, plano, papel, dono do registro) conferidos no servidor ou no componente de confiança. Conferência só na tela não conta.
2. Nenhum segredo no código, no pacote entregue ao usuário ou no histórico. Segredo exposto é trocado, não só apagado.
3. Regra de acesso no banco ligada e restritiva em toda tabela, desde o primeiro dia.
4. Login feito por biblioteca ou serviço consolidado, nunca escrito à mão.
5. Toda chamada paga (modelo de inteligência artificial, envio de mensagem) com limite por usuário, tamanho máximo, tempo máximo, trava de repetição e teto de gasto no provedor.
6. Nenhuma proteção desligada para um teste ou uma compilação passar.

## Como construir

- Antes de instalar uma dependência sugerida, confirme no registro oficial: existe, nome exato, idade, mantenedores, uso, vulnerabilidades. Fixe a versão no arquivo de trava (lockfile).
- Para cada ferramenta, leia os valores de fábrica da versão instalada e declare na configuração: modo de depuração desligado em produção, chave própria, proteção contra requisição forjada (CSRF), cookie `Secure`, `HttpOnly` e `SameSite`, lista fechada de origens (CORS) e de endereços aceitos, limite de tamanho, escape automático ligado.
- Consulta ao banco sempre parametrizada.
- Escreva o caminho de erro junto do caminho feliz: falha, vazio, repetido e fora de ordem negam por padrão.
- Ambiente de teste não toca dado nem serviço real.
- Antes de cobrar, enviar ou avisar outro sistema, o código confere o ambiente; fora da produção, só registra ou usa caixa simulada marcada `[TESTE]`.
- Registro de ações críticas, sem segredo nem dado pessoal desnecessário.

## Como provar

Escreva antes da proteção; o teste reprova sem ela e passa com ela.

- Chamar o servidor direto, sem a tela, com usuário sem permissão: recusado.
- Usuário A pede o registro do usuário B: recusado.
- Enviar preço ou papel alterado: ignorado.
- Procurar segredos no pacote final e no histórico: nada.
- Repetir a chamada paga acima do limite: bloqueada.
- Subir a configuração de produção sem a chave secreta: o programa não inicia.

## Erros comuns

- Comparar senha com igualdade simples; token sem validade; troca de senha que não encerra sessões.
- Aceitar qualquer origem, ou devolver a origem recebida, junto com credenciais.
- Redirecionar para endereço vindo do usuário.
- Buscar no servidor um endereço dado pelo usuário sem filtrar rede interna (SSRF, requisição forjada no servidor).
- Variável com prefixo público que leva segredo para o navegador.
- Aviso de pagamento aceito sem assinatura, horário e proteção contra repetição.
- Arquivo enviado aceito pela extensão, sem conferir conteúdo e tamanho.
- Variável global guardando dado de uma requisição para a seguinte.
- Mensagem de console de desenvolvimento na versão publicada, mostrando rotas, estado ou respostas internas.
