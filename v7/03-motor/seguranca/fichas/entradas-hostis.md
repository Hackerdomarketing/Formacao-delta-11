# Entradas hostis

**Vale para:** todo software que recebe dado de fora: formulário, endereço, cabeçalho, argumento de comando, arquivo, resposta de outro serviço ou de inteligência artificial, fila, ligação direta (deep link), troca entre processos. **Não se aplica quando:** o programa só usa constantes próprias.

## Nunca pode faltar
1. Dado nunca vira código: consulta a banco parametrizada; comando do sistema como lista de argumentos, sem interpretador (shell); modelo de página (template) escrito só pelo programa.
2. Validação no lado confiável, por lista do que é permitido (allowlist): tipo, tamanho, formato e valores.
3. Caminho de arquivo resolvido por completo e conferido dentro da pasta base.
4. Endereço vindo de fora, buscado pelo servidor, nunca alcança rede interna: falsificação de requisição pelo servidor (SSRF).
5. Dado externo nunca passa por desserialização capaz de criar objetos ou executar código, nem por `eval`.
6. Na dúvida ou no erro, negar; a mensagem de erro não mostra detalhes internos.

## Como construir
- Validar depois de decodificar e normalizar, e usar exatamente a forma validada.
- Onde parâmetro não serve (nome de coluna, tabela, ordenação, operador), mapear para lista fixa.
- Forçar o tipo simples: texto onde se espera texto, nunca objeto.
- No comando, pôr `--` antes de valores externos; sem suporte, recusar valor que comece como opção.
- Escapar na saída, conforme o destino (HTML, atributo, endereço, script). Texto traduzido e interpolação de tradução também.
- Planilha exportada: todo texto de fora sai como texto, sem exceção para o que parece inofensivo. Prefira o formato próprio, com célula do tipo texto, ao CSV. Em CSV: campo entre aspas, aspas dobradas e apóstrofo antes de `=`, `+`, `-`, `@` (e formas de largura dupla), tabulação ou quebra de linha.
- Endereços: permitir só esquemas e destinos esperados; conferir o endereço de rede já resolvido, conectar nele, conferir cada redirecionamento, limitar tempo e tamanho.
- Gravar só campos listados; papel, preço e dono vêm do servidor.
- Expressão regular: limitar o tamanho antes; validação casa o valor inteiro; texto do usuário entra escapado; tempo esgotado é inválido.
- Em JavaScript, chave de fora: `Map` ou `Object.create(null)`; esquema estrito recusa chave desconhecida, inclusive `__proto__` e `constructor`, antes de mesclar.
- Desligar entidades externas ao ler XML.
- Sem credencial de teste em produção; transporte cifrado.

## Como provar
Teste antes, com o ataque, exigindo recusa ou texto literal: reprova sem a proteção, passa com ela.
- Banco: `' OR '1'='1`; objeto `{"$ne": null}` no lugar de texto.
- Comando: `a; echo marcador`; valor começando com `-`.
- Página: `<img src=x onerror=alert(1)>`, também vindo de tradução e de registro salvo.
- Caminho: `../../x`, caminho absoluto, ligação simbólica (symlink).
- Endereço interno: `127.0.0.1`, `169.254.169.254`, `[::1]`, redirecionamento para eles.
- Planilha exportada: célula começando com cada caractere acima abre como texto.

## Erros comuns
- Limpar texto com expressão regular ou aspas manuais.
- Confiar em dado do próprio banco que veio de fora.
- Achar que juntar caminhos protege: parte absoluta descarta a base.
