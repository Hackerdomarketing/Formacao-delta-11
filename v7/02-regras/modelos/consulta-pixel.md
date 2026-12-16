# Base de consulta — Aparência

## Como desenhar uma tela

Antes de desenhar, leia `design-de-interface.md`: o lema, a cara intocável do produto que já existe e a crítica de designer que se faz na foto antes de entregar.
Comece pela tarefa principal da tela, numa frase. Uma ação principal por tela, na cor de ação; o resto é secundário ou vai para o menu "…". A página mostra a coisa de verdade (a miniatura, a própria página), não o esqueleto dela.
Desenhe todas as telas da tarefa e todos os estados de cada uma, pelo mapa de `design-estados-e-telas-completas.md`: vazio (com o primeiro passo), carregando (o espaço da peça final), falha (a frase e a saída), sucesso e os outros que o produto tem. Antes de desenhar, ache o melhor que existe para aquela tarefa, pesquisado na internet e visto em imagens reais (`design-de-interface.md`, "Ver antes de desenhar"), e diga de que produto e tela você rouba, e por quê: rouba-se a disposição, nunca a cara.
Antes de entregar, ponha a foto de cada tela que mudou (`.delta-11/esteira/capturas/`, da versão que entrou por último) ao lado da mesma tela na direção escolhida; diferente, conserte ou avise o CRONOS.
Na tela, só palavras do dia a dia: nada de medida técnica, código de cor à vista ou nome de peça de código. Cor, espaço e fonte, só pelos nomes do `tema.css`: valor solto no código é valor fixo no meio, e o Inspetor o devolve.

## Espaço e legibilidade

Comece na menor tela prevista. Se um rótulo longo ou texto ampliado estourar a área, deixe a caixa crescer e o texto quebrar. Aplique os valores de cor e espaçamento do produto. Teste a leitura com o tema e o fundo de cada estado.

## Estados visuais

Preserve um contorno de foco visível. A cor pode reforçar o erro, com uma marca visual que também funciona sem distinção de cores. Em carregamento, reserve o espaço aproximado da peça final para evitar saltos na tela.

## Movimento

Se a pessoa prefere movimento reduzido, mantenha o mesmo retorno visual sem deslocamentos. Aplique uma transição apenas quando ela ajuda a perceber a mudança de estado. Confira com teclado e toque, além do mouse.
