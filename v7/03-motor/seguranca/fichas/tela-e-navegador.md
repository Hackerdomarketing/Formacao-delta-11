# Tela e navegador

**Vale para:** sites, extensões de navegador, telas web embutidas e uso fora de linha. **Não se aplica quando:** não há interface que interprete conteúdo (servidor puro, linha de comando).

## Nunca pode faltar
1. Conteúdo de terceiros aparece como texto; marcação só passa por higienizador consagrado, como última transformação.
2. Endereço usado em link, redirecionamento ou janela é validado por lista permitida de esquema e destino.
3. Nada secreto vai no código entregue ao aparelho; permissão é decidida no servidor.
4. Mensagem entre janelas, abas ou partes de extensão confere origem exata, remetente e formato.
5. Cookie de sessão é `HttpOnly`, `Secure` e `SameSite`; ações que mudam estado exigem proteção contra pedido forjado por outro site.
6. Saída e troca de conta limpam armazenamento, caches e trabalhador de segundo plano.
7. O que o programa desenha em página alheia, ou a pessoa digita ali, está ao alcance do script dela. Conteúdo privado é mostrado e digitado só em superfície isolada, de origem própria: janela do programa, painel do navegador ou quadro (iframe) com endereço do programa. A página pode cobrir ou trocar o quadro: ação sensível se confirma na janela ou painel. Caixa na página, mesmo em árvore separada (shadow DOM) fechada, não basta.

## Como construir
- Use o escape automático; evite atalhos que inserem marcação crua ou executam texto.
- Política de segurança de conteúdo (CSP): scripts só de origens próprias ou com número único por resposta (nonce); sem `unsafe-inline` e `unsafe-eval`; `frame-ancestors` contra enquadramento, salvo no quadro do item 7.
- Scripts externos: resumo de integridade ou hospedagem própria.
- Compartilhamento entre origens (CORS): lista exata; nunca refletir a origem recebida com credenciais.
- Extensão: permissões e sites mínimos; segredos só no processo de fundo; página visitada é entrada hostil. O dado privado chega à superfície pelo processo de fundo, nunca por mensagem, atributo ou endereço que a página leia.
- Ao serviço só vai o dado que a função em uso precisa e o aparelho não resolve sozinho; páginas visitadas e texto digitado não saem por conveniência.
- Formulário grava na conta e no destino da abertura; mudou a conta, não envia.
- Não grave credenciais em `localStorage`.

## Como provar
Teste antes, em navegador: reprova sem a proteção, passa com ela.
- Nome `<img src=x onerror=...>` aparece como texto e não executa, inclusive no painel.
- Link `javascript:` e retorno `//externo` rejeitados.
- Script da página visitada procura o texto privado mostrado e escuta a digitação: não obtém nada.
- Rede observada ao navegar e digitar: só sai o que a função em uso precisa.
- Conta trocada com formulário aberto: envio recusado.
- Mensagem de origem estranha não dispara ação.
- Após sair, conta seguinte não vê nada da anterior, mesmo fora de linha.
- Cabeçalhos de segurança presentes.

## Erros comuns
- Confiar em escape e inserir Markdown ou resposta de IA como marcação.
- Enviar dado sensível a `*`.
- Análise ou gravação de sessão capturando campos sensíveis.
