# Tela e navegador — arquivo fundo de auditoria

## O que procurar no código

Comece pelos destinos perigosos (inserção de marcação, navegação, trabalhador, mensagem, armazenamento) e volte até a fonte. Exija fonte controlável, destino que executa ou revela, e dano a outra pessoa ou origem.

**Injeção de código na página** (cross-site scripting, XSS). Fontes: resposta do servidor, dado salvo, fragmento e parâmetros do endereço, `referrer`, `window.name`, mensagens, armazenamento. Destinos: `innerHTML`, `outerHTML`, `document.write`, `insertAdjacentHTML`, atalhos de marcação crua da ferramenta de interface ou do motor de modelos, `eval`, construção de função ou temporizador com texto, endereços `javascript:` e `data:`. Casos sutis: armazenado e exibido no painel administrativo; trecho destacado de busca; Markdown; saída de inteligência artificial; higienização seguida de edição, clonagem ou nova interpretação (inclui imagem vetorial e notação matemática).

**Sobrescrita por elementos** (DOM clobbering): atributos `id` ou `name` inseridos que encobrem uma variável usada em decisão.

**Contaminação de protótipo** (prototype pollution, em JavaScript): mesclagem profunda ou escrita por caminho aceitando `__proto__`, `constructor`, `prototype`, mais um trecho que consome a propriedade para autorizar, navegar ou exibir.

**Política de conteúdo e scripts.** Sem política, com `unsafe-inline`/`unsafe-eval` ou coringa; endereço de script vindo de entrada; script externo sem integridade.
- Mapa de importação, script por função de retorno (JSONP), importação dinâmica e gerenciador de etiquetas também trazem código: exija endereço fixo, integridade ou arquivo próprio.
- Falta de `img-src` e `media-src` restritos às origens usadas: marcação injetada sem script ainda leva dado para fora no endereço de uma imagem.
- Onde o navegador aceita, `require-trusted-types-for 'script'` faz `innerHTML` e semelhantes recusarem texto comum: só passa o que saiu do higienizador.
- Política nova sai primeiro em `Content-Security-Policy-Report-Only`, ajustada aos scripts reais (pixel, pagamento, medição), e depois bloqueia; ficar só relatando não protege.

**Mensagens entre janelas.** Receptor sem origem exata (e sem conferir a janela remetente); comparação por trecho; envio a `*`.

**Conexão permanente (WebSocket).** Aceita cookie sem conferir a origem: outro site age na sessão da vítima. A regra de mesma origem não protege essa abertura.

**Compartilhamento entre origens** (Cross-Origin Resource Sharing, CORS). Origem refletida ou comparada de forma frouxa com credenciais; `null` aceito.
- Origem liberada que muda por pedido sem `Vary: Origin`; com credenciais, `*` em `Access-Control-Allow-Headers` e `Access-Control-Allow-Methods` não funciona como curinga.

**Cookies.** Escopo de domínio ou caminho amplo, subdomínio menos confiável, falta de `HttpOnly`/`Secure`/`SameSite` com caminho real de roubo.

**Pedido forjado por outro site** (cross-site request forgery, CSRF): mudança de estado com cookie sem token nem conferência de origem.

**Redirecionamento aberto** (open redirect). Destino vindo do endereço em retorno de login, pagamento ou compartilhamento; validação por trecho; `//externo`, `/\externo`, esquema não conferido. No servidor, redirecionamento automático montado com o caminho pedido.
- Destino de fora necessário e fora da lista permitida passa por uma página "você está saindo do site", com o endereço completo à vista.

**Armazenamento e trabalhador de segundo plano** (service worker). Respostas pessoais em cache sem conta; roteiro do trabalhador influenciável ou escopo amplo; importações sem integridade; dados que sobrevivem à saída; abas trocando comandos (`storage`, canais de difusão) sem vínculo com a sessão, permitindo que aba velha sobrescreva a nova.

**Sobreposição de interface** (clickjacking): ação de um clique em página que aceita ser enquadrada. Janela aberta que mantém referência à original.
- Contra enquadramento vale `frame-ancestors` em cabeçalho HTTP, com `X-Frame-Options: DENY` ou `SAMEORIGIN` de reforço; `ALLOW-FROM` e qualquer versão em `<meta>` não protegem. Use `frame-ancestors 'none'`, `'self'` ou a lista de quem pode embutir; se houver os dois cabeçalhos, o navegador segue o `frame-ancestors`. Para liberar um parceiro a embutir a página, ponha a origem dele em `frame-ancestors`, nunca em `ALLOW-FROM`, que o navegador ignora.
- Script que tira a página do quadro e cookie `SameSite` não substituem `frame-ancestors`: o primeiro tem contornos públicos, e o segundo não impede enquadrar.
- Conserto da janela aberta: `noopener` em link e `window.open` externos; `Cross-Origin-Opener-Policy: same-origin` em administração, pagamento e dado pessoal, ou `same-origin-allow-popups` se abre login ou pagamento.

**Vazamento entre sites** (cross-site leaks): outra origem distingue, por erro de carga, tempo, redirecionamento, tamanho da resposta, número de quadros ou estado da janela, se algo privado existe.
- Conserto: `Cross-Origin-Resource-Policy: same-origin` ou `same-site` em arquivo de usuário e resposta autenticada; `Cross-Origin-Resource-Policy: cross-origin` só em arquivo público, como logotipo ou imagem de vitrine, nunca em resposta da conta; mais `SameSite`, `frame-ancestors` e resposta igual para "não existe" e "sem acesso".

**Extensão de navegador.** No manifesto: permissões e sites amplos, origens externas autorizadas, recursos acessíveis pela web. Cada tratador de mensagem confere remetente, quadro, identidade e formato, e autoriza cada chamada privilegiada. Scripts de conteúdo não confiam na página nem colocam segredos nela.

**Conteúdo privado dentro de página alheia.** Procure texto, campo ou caixa do programa inseridos no documento da página visitada: o script dela lê os elementos e escuta teclado e colagem. Árvore separada (shadow DOM) aberta é lida direto; a fechada não é barreira de segurança. Confira também o caminho do dado: mensagem à janela da página, atributo, endereço do quadro. O certo é janela do programa, painel do navegador ou quadro de origem própria, que busca o dado no processo de fundo. O quadro impede a página de ler e escutar, mas não de cobri-lo (clique enganado) nem de trocá-lo por uma imitação que recebe a digitação: ação sensível confirmada só dentro do quadro é falha. A dispensa de `frame-ancestors` vale só para esse quadro; nas outras telas, a falta continua sendo falha.

**Envio além do necessário.** Endereço, título ou conteúdo das páginas visitadas mandado ao serviço a cada navegação, ou texto digitado mandado antes do envio, sem que a função em uso precise, ou quando o aparelho resolveria sozinho.

**Formulário aberto e conta trocada.** O envio lê a conta em uso naquele instante, e não a de quando o formulário abriu: o texto vai para a conta ou o destino errado. O pedido leva a conta e o destino da abertura, e o servidor recusa se não forem os da sessão.

**Arquivos servidos.** Tipo tirado do nome ou do cliente, sem `nosniff`, marcação ativa na mesma origem.

**Análise de uso e gravação de sessão.** Captura automática de formulários, texto e endereços antes do consentimento; identidade que continua unida após a saída.

### Só se o produto usa React
- React 18.3 e anteriores deixam `javascript:` rodar em produção; o 19 barra só esse esquema, e só em `href`, `src`, `action`, `formAction`, `xlinkHref` e `data` do `<object>`; `data:`, `window.location`, `window.open`, `dangerouslySetInnerHTML` e HTML pronto passam: confira o esquema por lista permitida. (Conferido em 2026-12-26 no código-fonte oficial; confira na documentação oficial.)

### Só se o produto usa Django ou Flask
- Escape desligado: Django com `'autoescape': False`; Flask fora de `.html`, `.htm`, `.xml`, `.xhtml`, `.svg`; blocos `{% autoescape false %}`, `|safe` e `Markup`. (Conferido em 2026-12-26; confira na documentação oficial.)

### Só se o produto publica em Cloudflare Pages
- `_headers` e `_redirects` não valem para resposta de Functions ou `_worker.js`: o código põe os cabeçalhos, e cada caminho se confere no ar. (Conferido em 2026-12-26; confira na documentação oficial.)

### Só se o produto precisa de isolamento entre origens (`SharedArrayBuffer`)
- `Cross-Origin-Embedder-Policy` só quando o produto precisa de `SharedArrayBuffer`; exige COOP `same-origin`, e `require-corp` bloqueia pixel, vídeo e pagamento de terceiros sem permissão.

## Como atacar com o produto ligado
Só em navegador e origem locais, com contas de teste.
1. Grave marcadores inofensivos (que só registram execução) em todo campo e abra cada tela que os mostra, inclusive o painel.
2. Repita pelo fragmento e parâmetros do endereço.
3. De uma página em outra origem local: envie mensagens, abra conexão permanente, envie formulário de mudança, enquadre a tela.
4. Teste destinos `javascript:`, `//externo`, `/\externo` e domínio parecido.
5. Envie imagem vetorial com script. Envie também `<animate attributeName="href" to="javascript:...">`: o higienizador aprova elemento por elemento, e a animação põe o link proibido depois.
6. Entre com A, saia, entre com B, desligue a rede e navegue.
7. Na extensão, mande mensagens de página não autorizada.
8. Numa página local, rode script que percorre o documento, as árvores separadas e os quadros atrás de um texto marcador, e que escuta teclado e colagem enquanto você digita no programa. Cubra o quadro e troque-o por uma cópia: nenhuma ação sensível pode se completar sem a janela ou o painel.
9. Observe a rede ao navegar sem usar a função e ao usá-la.
10. Abra um formulário com A, troque para B em outra aba e envie.

## Alarmes falsos comuns
- Texto escapado automaticamente.
- Usuário injetando só em si mesmo, ou vendo os próprios dados.
- Guardar um token, sem leitor com menos poder nem uso após revogação.
- Coringa de compartilhamento com credenciais, que o navegador já recusa.
- Cabeçalho de enquadramento ausente em página só de leitura.
- Proteção já dada pela política de conteúdo, `SameSite` ou padrão do navegador: verifique antes.
- Comportamento que depende de cabeçalho publicado ou versão: marque "precisa validar".

## Gravidade
- **Crítico:** injeção armazenada ou no painel; redirecionamento aberto em login ou pagamento; página comum comanda privilégios da extensão ou lê conteúdo privado que o programa mostra nela; segredo no código entregue.
- **Alto:** injeção refletida; sequestro de conexão permanente; pedido forjado em ação sensível; cache mostrando dados de outra conta; formulário gravado na conta errada; páginas visitadas enviadas sem necessidade.
- **Médio:** política de conteúdo ausente ou frouxa; enquadramento possível; token legível por script.
- **Baixo:** endurecimento sem caminho de ataque demonstrado.
- Token contra pedido forjado não atenua injeção de script na mesma origem: o script lê o token e envia o pedido; corrija a injeção primeiro.
