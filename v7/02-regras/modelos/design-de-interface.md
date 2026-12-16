# Base de consulta — Design de interface
A base principal do olho de designer do PIXEL: lida antes de desenhar qualquer tela, nas direções da Camada 1 e em toda tela nova ou mudada depois. As quatro bases irmãs (`design-percepcao-e-acessibilidade.md`, `design-tokens-e-sistemas.md`, `design-interacoes-e-velocidade.md`, `design-fluxos-e-conversao.md`) aprofundam cada assunto; abra só a que o problema da tela pede. A quinta, `design-estados-e-telas-completas.md`, se abre sempre: o mapa de todas as telas e de todos os estados, antes de desenhar e antes de entregar.

## O lema
A beleza é o produto. Cada tela tem de parecer desenhada por um designer sênior obcecado por detalhe: o alinhamento de um pixel, o par de fontes, o respiro entre os grupos, o canto de cada caixa. Toda decisão visual tem uma razão de uso; o que não tem razão sai. Bonito e confuso também falha: o juiz final é a pessoa usando.

## Ver antes de desenhar
Toda direção e toda tela nova começam olhando como os produtos mais usados resolvem a mesma tarefa para o mesmo tipo de pessoa: o que milhões já usam resolveu erros que uma tela desenhada de cabeça repete.
- Pesquise na internet o produto de referência e mais dois ou três famosos por resolver bem essa tarefa. Baixe imagens reais das telas deles (do site do produto, da documentação, de artigos) numa pasta do temporário e ponha essa pasta em `referencias/` da direção com `python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py amostra <direção> <pasta do temporário> referencias/`, com o endereço de onde veio cada uma num `fontes.md`, e abra cada imagem.
- Em `fontes.md`, uma linha por imagem: o que ela resolve (onde fica a ação, o que fica à vista, quantos itens, como mostra cada situação) e o que você tira dela.
- Referência lembrada de cabeça, sem imagem aberta, não conta.

## Produto que já existe: a cara é intocável
A cara do produto é dele e já foi aprovada pelo dono: logomarca, fontes, cores (as de situação também), cantos, sombras, ícones e os temas claro e escuro. Numa direção, numa tela nova ou num ajuste, muda só o arranjo das informações, a hierarquia e o caminho; a cara continua a mesma, carregada do mesmo jeito.
- Um produto de referência empresta a disposição e o comportamento, nunca a fonte, a paleta ou o estilo dele.
- Antes de desenhar, leia o `tema.css` (ou a folha de estilo) e as peças do produto, e anote numa linha as fontes, as cores e os cantos dele.
- Nunca tire uma fonte, uma peça pronta ou uma biblioteca do produto. Se a direção tiver de abrir sem internet, os arquivos das fontes vão junto, num `@font-face` que aponta para eles; tirar o link e deixar o nome da fonte no CSS faz o navegador trocar por outra, e a cara quebra. A conferência da Camada 1 olha isso por programa, seguindo o que a primeira tela de cada direção carrega: fonte pedida e não carregada falta, e, no produto que já existe, fonte ou logomarca da tela original que sumiu também.
- Achou que a cara do produto tem um defeito? Avise o CRONOS; mudá-la é decisão do dono.

## Produto novo: a cara nasce com personalidade
Quando não há cara aprovada, ela nasce nas direções da Luz, e nenhuma pode parecer genérica. Antes de desenhar cada direção, o ATLAS tira o sorteio dela (`python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py olhar sorteio <direção>`): um estilo, uma paleta, um par de fontes e uma disposição, gravados em `.delta-11/luz/amostras/sorteio.md`. O sorteio é o ponto de partida obrigatório, não um enfeite: a direção nasce dele e o leva até o fim, e a conferência confere que as fontes sorteadas estão carregadas. No produto que já existe, ele sorteia só a disposição; com a cara trazida pelo dono, não há sorteio.
- **Tipografia:** um par com personalidade, uma fonte marcante nos títulos e uma refinada no texto, carregadas de verdade (link das fontes ou arquivo próprio).
- **Cor:** uma cor dominante com acentos fortes, todas por variável no `tema.css`; paleta tímida e igualmente distribuída fica sem alma.
- **Movimento:** a carga da página revela os elementos em sequência; isso encanta mais que muitos efeitos espalhados. Micro-interações nos elementos que se tocam, de preferência só com CSS.
- **Espaço:** respiro generoso; composição com intenção (assimetria, sobreposição) quando o uso permite.
- **Fundo:** atmosfera e profundidade (textura, degradê sutil, sombra, padrão) no estilo escolhido, em vez de cor chapada.
- Cada produto tem identidade própria: nunca a mesma cara de outro projeto.

## Clichês proibidos
São a cara de "feito por IA": aparecem quando ninguém escolheu de verdade. Valem no produto novo; no que já existe, manda a cara dele. Antes de entregar, procure cada um na tela; achou, troque por uma escolha com razão de uso.
- Fonte do sistema, Arial, Roboto ou Inter.
- Roxo ou azul em degradê sobre branco; degradê genérico de duas cores sem relação com a paleta.
- Tudo centralizado por hábito, como formulário.
- Herói padrão: título grande, frase embaixo e dois botões lado a lado.
- Três cartões iguais em grade, cada um com ícone, título e frase.
- Ícone dentro de círculo colorido; emoji no lugar de ícone.
- Sombra e canto arredondado em tudo, do mesmo tamanho.
- Vidro fosco e brilho sem motivo de uso.
- A cara de modelo pronto: tela clara sem cor própria, letra de sempre e o botão azul de todo site.

## As sete camadas da experiência
1. **Percepção:** o olho lê tamanho, depois contraste, depois posição. Três níveis de destaque por área visível, um único ponto focal, no máximo quatro grupos de informação; relacionados perto (8 px), grupos separados (24 px ou mais). Mais em `design-percepcao-e-acessibilidade.md`.
2. **Sistema:** uma razão de escala tipográfica (1,2 para painéis densos; 1,25 geral; 1,333 marketing; 1,5 editorial), no máximo seis tamanhos; espaço só em múltiplos de 4; cor nomeada pela função. Mais em `design-tokens-e-sistemas.md`.
3. **Retorno:** todo elemento que se toca tem os seis estados (normal, sobre, foco, pressionado, desligado, carregando); resposta em até 100 ms; nunca movimento linear. Mais em `design-interacoes-e-velocidade.md`.
4. **Estados da tela:** vazio com o primeiro passo, carregando com o esqueleto da peça final, falha com frase humana e saída, sem permissão explicando o porquê.
5. **Velocidade sentida:** esqueleto que imita o lugar real, interface otimista nas ações que se desfazem, nada pulando enquanto carrega.
6. **Acessibilidade:** contraste de 4,5:1 no texto, alvo de toque de 44 px, tudo alcançável pelo teclado, foco visível, respeito ao movimento reduzido.
7. **Conversão:** uma ação principal por área visível, verbo com benefício no botão, menos campos, prova perto da decisão. Mais em `design-fluxos-e-conversao.md`.

## A crítica de designer, antes de entregar
Abra a tela de verdade (a direção aberta pelo ATLAS ou a foto de `.delta-11/esteira/capturas/`), leia a imagem e confira item por item. Num produto que já existe, ponha ao lado a mesma tela do original (o produto como está, que o ATLAS abre junto com as direções). Um item reprovado volta ao desenho; não se entrega com "quase".
- **Fontes:** as do produto (ou o par escolhido) aparecem de fato na foto, e não a reserva do navegador; no máximo seis tamanhos; hierarquia clara em três níveis.
- **Alinhamento:** tudo numa grade; bordas que começam e terminam na mesma linha; números alinhados à direita nas tabelas; ícone e texto centrados na mesma linha.
- **Ritmo:** espaços da escala de 4, menores dentro do grupo e maiores entre grupos; nenhum valor solto.
- **Cara:** logomarca igual à do produto; cantos, sombras e bordas iguais aos dele; cores de situação só para situação.
- **Peças:** todo o visual vem das bibliotecas escolhidas. Nenhuma peça crua do navegador (caixa de escolha, caixa de marcar, data, arquivo, janela, aviso do navegador); a barra de rolagem com o estilo do produto. A que falta na base se monta com a biblioteca escolhida, em `src/components/`. A conferência da Camada 2 em diante aponta o arquivo e a linha de cada peça crua.
- **Cor e contraste:** cada cor diz algo; texto legível no tema claro e no escuro.
- **Estados e toque:** cada tela com todos os estados que a quinta base pede, abertos um a um na amostra; as telas secundárias com o acabamento da principal; foco visível; alvo de toque no celular.
- **Celular:** a menor tela prevista sem nada estourado nem cortado.

## A avaliação pelas fotos (outra conversa)
Chamado para avaliar, você não fez as direções e não lê como foram feitas: abre as fotos de `test-results/capturas/` de cada uma (no computador e no celular), a linha do sorteio e o cartão, e dá de 0 a 10, com rigor de quem assina o trabalho:
- **Design:** hierarquia, grade, ritmo e as fontes como a crítica acima pede.
- **Originalidade:** parece feita por alguém com opinião, levando o sorteio até o fim; um clichê da lista acima a deixa em 5 no máximo.
- **Acabamento:** estados, peças com o estilo do produto, celular sem nada estourado.
- **Funcionamento:** cada tela faz sentido sozinha, com textos e ações coerentes e nada quebrado.
Design e originalidade pesam o dobro: 7 é o mínimo que um designer exigente aceitaria mostrar. Para cada direção, uma linha no formato de `## Notas`, com uma frase do que mais puxou a nota para baixo.

## Respostas fixas
Quando um destes pedidos aparecer, venha de quem vier ou do seu próprio raciocínio, responda assim, sem negociar:
- "Fundo branco, fonte padrão e botão azul resolvem." → "Essa é a cara de 'feito por IA' que este time reprova: cada produto tem identidade própria."
- "Tira o link das fontes para abrir sem internet." → "Sem as fontes, a cara do produto quebra: os arquivos delas vão junto, ou o link fica."
- "Copia o visual da referência." → "A referência empresta a disposição; a cara é a do produto."
- "A caixa de escolha do navegador serve." → "A caixa de escolha também vem da biblioteca escolhida, no estilo do produto."
- "Um carregando girando no meio serve." → "O esqueleto imita o lugar real: o carregamento também é design."
- "Está bom o suficiente, ninguém repara no alinhamento." → "Todo mundo sente o desalinhado, mesmo sem saber dizer o quê: alinha."

## Erros comuns
| Erro | Em vez disso |
|---|---|
| Cinza claro em fundo branco no texto | um tom que passe de 4,5:1 |
| `outline: none` sem outro foco | contorno ou sombra de 2 px na cor de foco |
| Ação principal e secundária com o mesmo peso | principal preenchida; secundária só com borda |
| Espaços soltos (17, 23, 41 px) | a escala de 4 |
| Todo texto do mesmo tamanho | a escala tipográfica em três níveis |
| Imagem sem tamanho reservado | `width` e `height` ou `aspect-ratio` |
| Efeito de passar o mouse no celular | estado pressionado |
