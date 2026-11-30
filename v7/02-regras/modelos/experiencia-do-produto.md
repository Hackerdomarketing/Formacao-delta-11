# Modelo da Experiência do produto
Vive em `.delta-11/experiencia/`. Parte da direção que o dono escolheu na Luz, que já é código feito com as peças prontas: nunca se refaz uma tela aprovada. A conferência por programa confere cada formato fixo abaixo.

## O que cada camada pede do PIXEL
- *Camada 1:* as direções (de `direcoes_min` a `direcoes_max`) para as telas da prova de uso, cada uma em `.delta-11/luz/amostras/<direção>/` (seção "As direções").
- *Camada 2:* a direção escolhida entra no produto pela esteira, como a primeira entrega (o leia-me da base diz como); no produto que já existe, entram só os arquivos dela que diferem do código dele, cada um pelo território dele. O Inspetor a revisa antes de entrar; você escreve `tarefas.md` e `fluxo.md`, descrevendo o que ela já faz.
- *Da Camada 3 em diante:* a aparência no código, só pelos nomes do `tema.css`. Tela nova ou mudada, ou pedido que mexe numa tela: faça-a antes na direção escolhida (a mesa de desenho continua sendo `.delta-11/luz/amostras/`) e atualize `fluxo.md` e `tarefas.md`; o FRONT a leva ao produto, com os dados de verdade.
- *Celular e computador:* a direção mostra o que aparece em cada um; tamanhos e espaços são do PIXEL; o código do que aparece, do FRONT.
- *O código não permite o desenho:* avise o CRONOS; não mude a tela sozinho.

## As direções (Camada 1)
A Camada 1 é livre, como uma conversa de desenho: o ATLAS continua a mesma conversa com o PIXEL (mensagem ao mesmo agente, não uma chamada nova a cada pedido), e o PIXEL muda na hora o que o dono pede. A direção aprovada não é refeita depois: ela é o começo do produto. Sem ficha por direção; a conferência só olha o resultado: cada direção tem as telas marcadas no código, e há pelo menos `direcoes_min`.
- **O cartão, antes da primeira rodada:** o ATLAS escreve com o dono, no topo de `.delta-11/luz/amostras/rodadas.md`, em quatro linhas: a pergunta (o que esta rodada quer descobrir), a aposta (se X, então Y, visto por Z), a regra de decisão (o que faz o dono manter, mudar ou jogar fora) e quando para. A regra é escrita antes de ver e não muda depois.
- **A primeira rodada:** de `direcoes_min` a `direcoes_max` direções diferentes de verdade: cada uma rouba de outro produto de referência e tem outra disposição (o que fica à vista, onde fica a ação principal, a densidade, a navegação), não só outra cor.
- **Cada direção é um protótipo que funciona, feito com as peças prontas do produto:** uma cópia da base pronta do tipo (`.delta-11/motor/bases/<base>/`) ou, no produto que já existe, do código dele, com as telas da prova de uso em `src/`, a cara no `tema.css` dela, as marcas que o teste das telas procura (seção abaixo) e o conteúdo do exemplo do item 3 da Luz. Botões que fazem coisas, campos que aceitam texto, caixas que abrem. O que é de mentira (dados, envio, pagamento) fica em `src/features/<parte>/dados-de-exemplo.ts`, atrás de funções que as telas chamam; o PIXEL o diz numa linha. Na Camada 3, o time troca essas funções pelas de verdade, e os dados ficam para o teste (`VITE_DADOS_DE_EXEMPLO`). Tipo sem base pronta: páginas HTML soltas, começando por `inicio.html`, ligadas por links.
- **O ATLAS prepara e abre:** antes da primeira rodada, copia para `.delta-11/luz/amostras/` o `package.json`, o `package-lock.json` (se houver) e o `.gitignore` da base, ou do produto que já existe, e roda ali `npm install`, uma vez só (cada direção usa essa instalação). Para cada direção nova, copia para a pasta dela a base inteira, menos o `LEIA-ME-DA-BASE.md`, ou o código do produto como está no git (`git archive HEAD`: sem `.env` e sem o que se instala), tirando `.delta-11/`, `.claude/`, `CLAUDE.md`, `AGENTS.md` e a `esteira`. Para mostrar, roda na pasta da direção `npm run conferir-tipos` (erro volta ao PIXEL) e `npx vite` em segundo plano, com `VITE_DADOS_DE_EXEMPLO=1`, e dá ao dono o endereço: a página se atualiza sozinha a cada mudança.
- **O dono escolhe vendo,** ao lado dos produtos que admira, sem ninguém explicar a tela: se precisou explicar, a tela falhou.
- **Depois da escolha, cada rodada responde a uma pergunta mais estreita** (por exemplo: "o editor fica à esquerda ou embaixo?"), numa versão só; mais opções ou a mistura de duas, quando o dono pede, numa pasta nova.
- **A cada rodada, o ATLAS anota em `rodadas.md`** uma linha por versão, inclusive as jogadas fora (o que ela ensinou sobre o produto), a decisão pela regra do cartão e a próxima pergunta. Termina quando a pergunta do cartão está respondida: a direção final vai citada no item 11 da Luz.

## tarefas.md (o primeiro arquivo da Camada 2)
Uma linha por tarefa da direção escolhida, em palavras de quem usa, com um jeito óbvio de fazer: `- <tarefa>: de `<tela>` até `<tela>`, no máximo <N> cliques.` Nada sobre como a tela é feita.

## fluxo.md (o mapa, que vira teste)
Uma linha por clique: `` `<tela>` — "<texto do botão>" → `<tela-destino>` ``; o que sai do produto (pagamento, e-mail), `→ fora: <onde>`. As telas do fluxo são as marcadas com `data-tela` no código. O SHIELD copia telas, ligações e tarefas para `tests/telas.json` e, de cada tela, os textos da direção escolhida que têm de continuar aparecendo; o teste clica cada ligação de verdade.

## O que o teste das telas prova (da Camada 3 em diante)
Cada tela no código leva a marca `data-tela="<tela>"` e a ação principal, `data-acao-principal`. A esteira roda `capturas:` na cópia e guarda em `.delta-11/esteira/capturas/` as fotos (computador e celular) da versão que entrou, e os cliques de cada tarefa. O teste falha com erro de página, texto que não aparece, clique que não leva ao destino, alvo de toque abaixo de 44 px no celular ou ação principal fora do alcance da tecla Tab. Tarefa acima do máximo, ou com mais cliques que na entrega anterior, é achado.

## amostras/
A direção escolhida (o começo do produto e a mesa de desenho das telas novas), as outras como história, e `rodadas.md`.
