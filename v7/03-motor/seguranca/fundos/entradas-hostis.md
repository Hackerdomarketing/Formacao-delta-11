# Entradas hostis — arquivo fundo de auditoria

## O que procurar no código
Método: listar as fontes externas, listar os destinos perigosos e seguir cada caminho entre eles, inclusive entre arquivos.

**Fontes esquecidas:** nomes de chaves, cabeçalhos, metadados de arquivo, registros importados, mensagens de fila, respostas de inteligência artificial, ligações diretas, troca entre processos, ponte com página embutida (webview), mensagens entre janelas sem conferência de origem, fragmento do endereço, armazenamento local.

- **Banco:** consulta montada por concatenação ou interpolação; uso da função "crua" da biblioteca de acesso; parâmetro cobrindo só valores enquanto coluna, ordem ou operador vêm de fora; banco de documentos aceitando objeto com operadores (`$ne`, `$gt`, `$regex`, `$where`).
- **Banco, filtros montados:** `.or()` e `.filter()` do cliente Supabase usam o texto como está; com dado do usuário, trocar por filtro específico ou lista fixa. A segurança por linha limita o alcance (conferido em 2026-12-26; confira na documentação oficial).
- **Banco, função chamada por `.rpc()`:** o perigo está dentro dela: SQL montado com `EXECUTE` ou `format` sobre o argumento recebido.
- **Banco de documentos que executa código:** além de `$where`, `$function`, `mapReduce` e `$accumulator` rodam JavaScript no banco; olhar também `$in`, `$nin`, `$exists` e `$expr` vindos de fora.
- **Mongoose:** `sanitizeFilter` vem desligado; ligar com `mongoose.set('sanitizeFilter', true)`, ainda retirar chaves com `$` e ponto, e tratar cada `trusted(` como brecha reaberta (conferido em 2026-12-26; confira na documentação oficial).
- **Modelo de texto dentro da consulta** também é código: o texto da consulta é do servidor, e o dado de fora entra só como parâmetro.
- **Comando:** `shell=True`, `sh -c`, `system`, crases; aspas caseiras; lista de argumentos em que o valor pode começar com `-` e virar opção.
- **Abrir arquivo em pasta de estranho:** abrir sem seguir atalho e sem esperar (cano ou aparelho prende o programa), e conferir no arquivo aberto que é arquivo comum.
- **Corpo em partes (multipart):** um leitor só, estrito; recusar nome de parte repetido, `filename` conflitante, separador malformado, campo no lugar de arquivo e tipo fora da lista.
- **Modelo de página e saída:** texto do usuário compilado como modelo; escape desligado (`|safe`, `raw`, `{{{ }}}`, `v-html`, `dangerouslySetInnerHTML`, `innerHTML`); endereço sem lista de esquemas (`javascript:`, `data:`); Markdown com HTML ligado; tradução editável por terceiros desenhada como HTML; idioma do cabeçalho usado para montar caminho de arquivo.
- **Modelo editado pelo cliente** (e-mail, página): motor sem lógica, ou com área isolada ligada que bloqueia objetos do programa; sem isso, é execução de código.
- **Idioma:** vem de lista fechada (`pt-BR`, `en`, `es`); o que não estiver nela vira o padrão, antes de montar caminho ou importação.
- **Calendário e contato exportados** (`.ics`, vCard): escapar quebra de linha, vírgula e ponto e vírgula; ligação de usuário nunca fica ativa.
- **Caminhos:** junção sem resolver o resultado; comparação por prefixo sem separador (`/base-outra` passa por `/base`); parte absoluta, letra de unidade ou caminho de rede; ligações simbólicas; byte nulo; conferir e abrir em momentos diferentes (corrida); nome de arquivo escolhido pelo chamador em vez de identificador opaco.
- **Falsificação de requisição pelo servidor:** endereço de aviso automático (webhook), imagem por endereço, prévia de ligação, conversor ou navegador sem janela que busca recursos; endereço salvo e usado depois sem nova conferência; endereço com usuário embutido; credencial mantida após redirecionamento para outro destino.
- **Faixas a recusar:** `0.0.0.0/8`, `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16` (inclui `169.254.169.254`), `::1`, `fc00::/7`, `fe80::/10`, `fd00:ec2::254` e IPv4 dentro de IPv6 (`::ffff:10.0.0.1`).
- **Classificar o endereço já convertido,** nunca o texto: IPv6 traduzido, identificador de zona (`%eth0`), IPv4 em octal ou hexadecimal, codificação repetida e separador ambíguo.
- **Toda resposta de nome aprovada:** cada A e AAAA, de novo na nova tentativa, na conexão reaproveitada e através de intermediário.
- **Porta e caminho fixos:** portas 80 e 443; soquete local e intermediário nunca vêm do pedido; tratadores `gopher`, `file` e `dict` desligados.
- **Busca disparada pela tela:** ação de servidor, carregador de página e proxy de imagem resolvem endereço relativo contra base fixa, nunca contra cabeçalho do visitante; credencial só vai a destino fixo.
- **Desserialização:** `pickle`, `marshal`, `yaml.load` inseguro, `unserialize` (e `phar://`), leitura de objetos Java ou XML que instancia classes, `BinaryFormatter`, JSON com marcador de tipo. Estado assinado com chave presente no repositório é falsificável.
- **Execução dinâmica:** `eval`, `Function`, motores de expressão, carregar classe ou módulo por nome externo.
- **Motor de regras ou fórmula do cliente:** texto da regra e nós da árvore são do servidor; dado de fora entra só como variável com tipo, sem objetos, reflexão ou métodos. Vale para código gerado, gravado e carregado depois.
- **Nome resolvido pelo programa:** função de retorno, caminho de inclusão, busca de nomes em diretório (JNDI), extração de variáveis e chave de configuração passam por lista fechada por chamador; carga remota desligada; sem recuo para nome interno.
- **Função feita para entrada confiável:** leitor ou fusão de configuração (expande variável de ambiente, inclui arquivo, interpola, aceita curinga) chamado com dado de fora; dizer qual comodidade o atacante passa a controlar.
- **XML:** definições de tipo, entidades externas ou inclusão ligadas.
- **XSLT e esquema:** esquema externo, importação de folha de estilo, `document()` e funções de extensão desligados; conferir o padrão da biblioteca na versão travada.
- **Atribuição em massa (mass assignment):** corpo inteiro gravado no registro; lista de proibidos.
- **Poluição de protótipo (prototype pollution):** fusão recursiva aceitando `__proto__`, `constructor`, `prototype`.
- **Conserto da poluição:** dicionário com chave de fora em `Map`, `Set` ou `Object.create(null)`; esquema estrito antes da mescla. Bloquear só `__proto__` não basta: `constructor.prototype` contamina igual.
- **Reforço:** `Object.freeze(Object.prototype)` onde os testes permitirem; no Node, `--disable-proto=delete`, só como camada extra.
- **Expressão regular explosiva (ReDoS):** repetição aninhada; expressão construída com entrada.
- **Expressão de validação:** casa o valor inteiro (`fullmatch`, ou âncoras de começo e fim do texto, não da linha); tempo esgotado conta como inválido.
- **Expressão montada com texto do usuário:** busca literal, ou escapar antes; no texto de substituição, `$&`, `$1` e `\1` vindos do usuário são interpretados: passar função ou escapar.
- **Outras injeções:** quebra de linha ou bytes de controle de terminal em registro e saída; cabeçalho de e-mail ou resposta; fórmula em planilha exportada; filtro de diretório (LDAP).
- **Diretório (LDAP):** escape de filtro para filtro e escape de nome (DN) para nome; atributos por mapa fixo.
- **Sistemas secundários:** dado hostil que chega ao cache, ao índice de busca e à ferramenta de análise e é lido ou desenhado lá.
- **Registro que aceita ordem de estranho:** campos de fora ficam num campo próprio, sem trocar gravidade, origem, hora ou usuário; alarme, bloqueio e agente de IA agem pelo campo gravado pelo sistema.
- **Letras invisíveis:** procurar no código, na diferença e em textos que agentes leem: controles (menos tabulação e fim de linha), U+00AD, U+061C, U+180E, U+200B a U+200F, U+2028 a U+202E, U+2060 a U+206F, U+FEFF, U+FFF9 a U+FFFB, U+E0000 a U+E007F; mostrar como `\uXXXX`. Em código, sem motivo, é achado.
- **Planilha exportada:** além de `=`, `+`, `-` e `@`, iniciam fórmula a tabulação, as quebras de linha e as formas de largura dupla (`＝`, `＋`, `－`, `＠`). Aspas e separador dentro do texto abrem célula nova: sem escape, a fórmula entra pelo meio. Exceção para o que parece inofensivo é falha. O apóstrofo pode se perder quando o Excel salva e reabre o CSV; a tabulação dentro das aspas resiste, mas muda o dado. No formato próprio da planilha, a célula é gravada com tipo texto.
- **Segunda ordem:** salvo com segurança e usado depois sem ela (apelido vira caminho, nome de campo vira expressão de consulta, texto aparece sem escape no painel administrativo).
- **Forma diferente:** valida antes de decodificar, ou compara identificador sem normalizar Unicode e maiúsculas.
- **Nomes que parecem iguais:** normalizar não basta, o `а` cirílico continua outro; em nome de usuário, loja e domínio mostrado, recusar mistura de alfabetos ou comparar a forma confundível.
- **Valor do outro lado:** identificador, índice, tamanho, número de ordem e nome de estado recebidos são conferidos contra o que este lado criou ou espera; vale para o cliente lendo o servidor.
- **Acima do limite de inspeção:** o que passa do tamanho que o filtro, o antivírus ou o leitor inspeciona, ou que ele não interpreta, é recusado, nunca liberado.
- **Falha aberta:** `catch` que segue como autorizado ou válido.
- **Validador de formato que decide algo:** dígito verificador, número de cartão, conta bancária, código postal, telefone ou documento que libera pagamento, identidade ou permissão segue o formato publicado (tamanho mínimo e máximo, separadores, conjunto de dígitos) e aceita só valores válidos. Só é falha quando a decisão atravessa uma fronteira de confiança ou atinge outra pessoa.
- **Lista do óbvio:** senha ou chave fixa; comentário de pendência sobre segurança; depuração ativa quando a variável não existe; credencial de teste válida em produção; `/debug`, `/admin`, `/metrics`, `/.env` abertos; redirecionamento aberto por `next`, `return`, `redirect` (inclusive `//outro` e `/\outro`); mapas de código-fonte publicados; erro mostrando pilha ou consulta.
- **Lista do óbvio, parte que saiu da ficha:** cookie sem `HttpOnly`, `Secure` e `SameSite`; origem cruzada (CORS) com curinga e credenciais; depuração ligada por padrão (regras nas fichas `tela-e-navegador`, `login-e-sessao` e `armadilhas-de-codigo-feito-por-ia`).

## Só se o produto usa Superset ou modelo de texto na consulta
- `ENABLE_TEMPLATE_PROCESSING` executa modelo Jinja no servidor e vem desligado; só ligar se todo editor de conjunto de dados é administrador. `url_param()` deixa o endereço mudar o SQL; `filter.get('val')` volta sem escape: usar `|where_in`, nunca concatenar (conferido em 2026-12-26; confira na documentação oficial).

## Só se o produto tem servidor de frente (nginx)
- `$uri` e `$document_uri` vêm decodificados: em `return`, redirecionamento ou cabeçalho, `%0d%0a` acrescenta cabeçalhos; usar `$request_uri`, que serve para repetir o endereço, nunca para decidir acesso por caminho (conferido em 2026-12-26; confira na documentação oficial).

## Só se o produto usa ASP.NET com ViewState
- Desligar o MAC do ViewState já é proibido desde a atualização KB 2905247; o risco está na `machineKey`: gerada na hora, nunca copiada de exemplo ou da internet, guardada cifrada, igual no grupo e trocada na suspeita. Trocar não remove acesso escondido já plantado (conferido em 2026-12-26; confira na documentação oficial).

## Só se o produto grava arquivo no Windows
- Recusar antes de juntar: dois-pontos (fluxo alternativo; `foto.php::$DATA` grava `foto.php`), `\\?\`, `\\.\`, `\\?\GLOBALROOT`, `C:arquivo`, nome terminado em espaço ou ponto, e os reservados `CON`, `PRN`, `AUX`, `NUL`, `COM1` a `COM9`, `LPT1` a `LPT9` (com ¹, ², ³), também com extensão (conferido em 2026-12-26; confira na documentação oficial).

## Como atacar com o produto ligado
Somente em cópia local, com usuário e dados de teste.
1. Anotar cada campo, parâmetro, cabeçalho e argumento.
2. Banco: enviar aspa simples e observar erro; comparar respostas de condição verdadeira e falsa; trocar texto por objeto com operador.
   Cargas a mais: `admin'-- `, `" OR ""="`, `{"$gt": ""}`, e o par ` AND 1=1` / ` AND 1=2`, repetindo a verdadeira para descartar oscilação.
3. Comando: separadores e substituição que criem um arquivo marcador na pasta de teste; valores que pareçam opções.
4. Página: inserir marcação com marcador em todo texto salvo e abrir todas as telas que o mostram, inclusive a administrativa; testar `{{7*7}}` e variações do modelo.
5. Caminho: `../`, versões codificadas e duplamente codificadas, caminho absoluto, ligação simbólica dentro da pasta.
6. Rede: subir um servidor local marcador e pedir ao produto que o busque; testar laço local, redes privadas, endereço de metadados, IPv6 mapeado, IPv4 em decimal, redirecionamento e nome que resolve para endereço interno.
   Também cada forma rara do endereço interno, porta diferente de 80 e 443, e nome com um A público e um AAAA interno.
7. Acrescentar campos extras na gravação (`papel`, `dono`, `preco`) e reler o registro.
   Mandar `__proto__` e `constructor.prototype` no corpo e conferir `({}).marcador`.
8. Texto longo repetitivo em campos validados por expressão: medir o tempo.
   Mandar valor válido seguido de quebra de linha e texto: recusado.
9. Provocar erros e ler o que volta.
10. Exportar textos iniciados por cada caractere de fórmula, com e sem espaço depois, e com aspas e separador no meio; abrir no programa de planilha e ver se alguma célula virou fórmula.
11. Formulário em partes: cada caso malformado é recusado. Sequência fora de ordem, índice fora do limite e estado inexistente: recusados.

## Alarmes falsos comuns
- Consulta com aparência de interpolação que a biblioteca transforma em parâmetros (modelo marcado): conferir a função.
- Escape automático do modelo ativo e sem marcação de "cru".
- Lista de argumentos sem interpretador: não há injeção de comando, mas conferir injeção de opção.
- Concatenação apenas com constantes do programa.
- Eco dentro de resposta em JSON não é script ativo; erro 500 novo após a carga é suspeito, não prova.
- Chave publicável por desenho.
- Falta de uma segunda camada quando outra linha, citada, já garante o mesmo.
- Opção insegura sem caminho de um atacante até ela: não é achado.

Para afirmar falha, mostrar fonte, caminho, destino, quem controla e o que ganha.

## Gravidade
- **Crítico:** execução de comando ou código; injeção em banco; desserialização insegura; acesso à rede interna ou credenciais de nuvem; script salvo que roda na sessão de outro; atribuição em massa de papel ou dono.
- **Alto:** script refletido sem sessão sensível; leitura de arquivo fora da pasta com conteúdo limitado; expressão regular vinda do usuário que derruba o serviço.
- **Médio:** redirecionamento aberto; atribuição em massa de campo pouco sensível; fórmula em exportação; detalhes internos em erro.
- **Baixo:** falsificação de linha em registro; lista de proibidos onde não há campo sensível hoje.
