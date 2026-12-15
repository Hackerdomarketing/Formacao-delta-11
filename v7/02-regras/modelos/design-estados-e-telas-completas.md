# Base de consulta — todas as telas e todos os estados
Consultada pelo PIXEL antes de desenhar uma direção ou uma tela nova e antes de dá-la por pronta. A tela principal é a vitrine; o produto é julgado nas outras: a lista vazia, a configuração, o perfil, o erro, a sessão que venceu. Cada uma recebe o mesmo cuidado da principal, com a mesma cara, a mesma grade e o mesmo acabamento. O visual de cada estado está em `design-fluxos-e-conversao.md`; aqui está o que não pode faltar.

## 1. O mapa das telas, antes de desenhar
Parta de cada função listada em `rodadas.md` (ou de cada tarefa de `tarefas.md`). Para cada tarefa, liste toda tela por onde ela passa, da entrada à saída, e não só a do meio: a lista, o detalhe, a edição, a confirmação, o sucesso, a configuração, o perfil, a tela de entrar, a de "não encontrada" e a de "sem acesso". Depois confira o mapa contra o objetivo do produto: a tarefa que precisa de uma tela que não existe ganha a tela; a tela que não serve a nenhuma tarefa sai.

Para cada ação (botão, envio, exclusão, pagamento), escreva a árvore antes de desenhar:
```
Ação "Salvar alterações"
- deu certo: o que a pessoa vê, e para onde vai
- deu errado: a frase e a saída (o que foi digitado continua lá)
- desistiu: cancelar, voltar ou fechar: perde o que fez? avisa antes? guarda rascunho?
- demorou: o que aparece depois de alguns segundos? dá para tentar de novo?
```
O mapa e as árvores são o rascunho de trabalho do PIXEL; o `fluxo.md` continua só com os cliques que levam de uma tela a outra. O que vale é o resultado: cada estado existe na amostra (seção 5).

## 2. Os estados de toda tela que mostra dados
| Estado | O que tem de estar desenhado |
|---|---|
| Vazio, primeiro uso | o que é este lugar e o primeiro passo, num botão só |
| Vazio, busca ou filtro sem resultado | o termo procurado, uma sugestão e o jeito de limpar a busca (não é a mesma tela do primeiro uso) |
| Carregando | o esqueleto no lugar da peça final; e o que aparece se passar de alguns segundos |
| Falha ao carregar | a frase sem código técnico e a saída ("Tentar de novo", "Voltar") |
| Parcial | o que chegou aparece; o que faltou diz que faltou, no lugar dele |
| Cheio | com 1 item, com o normal e com centenas; nome curto e nome muito longo; número pequeno e enorme. Nada estoura, nada se sobrepõe |
| Sem acesso | o motivo, em palavras simples, e quem libera |
| Sem internet ou dado antigo | avisa que é o que estava salvo; nunca finge estar em dia |

## 3. Estados que dependem do tipo de produto
Passe por cada grupo e desenhe os que o produto tem.
- **Formulário:** intocado, preenchendo, inválido (a mensagem junto do campo; o texto é do FORM, o lugar e a aparência são seus), enviando (botão travado, sem envio duplo), enviado (o que acontece depois) e falhou (o que foi digitado continua).
- **Entrada e sessão:** sem entrar, entrando, sessão vencida (avisa e, depois de entrar de novo, volta ao mesmo lugar sem perder o que fazia) e sem permissão para aquela parte.
- **Conexão:** sem internet, lenta e reconectando.
- **Plano e pagamento:** grátis com limite (o que fica travado e como liberar), teste perto do fim, teste acabado, cobrança recusada, cancelado (com acesso até o fim do período, se for o caso).
- **Salvamento:** salvo, salvando, falhou ao salvar e duas mudanças em conflito.
- **Tempo:** novo, mudado há pouco, perto de vencer, vencido, arquivado, na lixeira (dá para recuperar? até quando?).
- **Permissão do aparelho** (câmera, localização, avisos): explique antes de pedir; se a pessoa negar, mostre o caminho sem ela.
- **Elemento que se toca:** os seis estados de `design-interacoes-e-velocidade.md`, mais selecionado e arrastando, quando existem.

## 4. Qual peça usar para cada retorno
| Situação | Peça | Cuidados |
|---|---|---|
| Resultado de uma ação ("Salvo", "Copiado") | aviso rápido, no canto | some sozinho em poucos segundos; com "Desfazer" quando a ação desfaz; erro grave não some sozinho |
| Decisão que pede atenção (apagar, cobrar, sair sem salvar) | caixa sobre a tela | o botão diz a ação ("Apagar projeto"), nunca "OK"; Esc fecha; clicar fora não fecha se houver algo digitado |
| Situação que continua (sem internet, teste acabando) | faixa no topo da tela ou da parte afetada | diz o que fazer; some quando a situação acaba |
| Lista longa | páginas numeradas para procurar algo; rolagem contínua para explorar | o fim da lista é dito; voltar ao topo fica fácil |
| Escolha entre muitas opções | lista de escolha com busca acima de dez opções | os escolhidos ficam à vista |
| Navegação | no celular, barra embaixo com 3 a 5 lugares; no computador, lateral; parte funda, trilha de onde se está | o lugar atual aparece marcado; toda tela tem volta |

## 5. Na amostra, todo estado se vê
O dono julga o que vê. Cada estado da seção 2 e os da seção 3 que o produto tem existem na direção, prontos para abrir: os dados de exemplo (`src/features/<parte>/dados-de-exemplo.ts`) trazem também o caso vazio, o com falha, o lento e o cheio, e a amostra troca de um para o outro sem mexer no código (por exemplo, `?estado=vazio` no endereço), só com `VITE_DADOS_DE_EXEMPLO`. Sem o parâmetro, a tela abre no estado normal. Na crítica de designer de `design-de-interface.md`, abra cada estado e cada tela secundária, não só a tela cheia.

## 6. Antes de entregar
Um item reprovado volta ao desenho.
- Toda tarefa vai do começo ao fim sem tela faltando; nenhuma tela sobra.
- Nenhum estado das seções 2 e 3 que cabe neste produto ficou sem desenho.
- Toda ação tem as quatro saídas da árvore: deu certo, deu errado, desistiu, demorou.
- Toda ação que apaga ou cobra pede confirmação ou deixa desfazer.
- Nenhum botão sem destino; nenhuma tela sem volta; nenhum beco.
- A mesma coisa tem o mesmo nome em todas as telas.
- As telas secundárias têm o acabamento da principal: mesma grade, mesmo ritmo, mesmas peças.
- Regra do negócio que você não sabe (o que acontece quando o teste grátis acaba, quem vê o quê): não invente em silêncio. Mostre na amostra a escolha mais comum e leve a pergunta, numa linha, a quem o chamou.

## Erros comuns
| Erro | Em vez disso |
|---|---|
| Desenhar só o caminho em que tudo dá certo | a árvore de cada ação, antes do desenho |
| Tela secundária com cara de rascunho | o mesmo acabamento da principal |
| Um único "vazio" para tudo | primeiro uso, busca sem resultado e falha são três telas |
| Supor o óbvio ("a pessoa sabe voltar") | volta visível em toda tela |
| Testar só com dados bonitos | 1 item, centenas, nome longo, número enorme |
| Erro que apaga o que a pessoa digitou | o formulário continua preenchido |
| Caixa sobre a tela que fecha ao clicar fora e perde o digitado | só fecha pelo botão ou pelo Esc, com aviso |
| Estado desenhado que ninguém consegue abrir | o estado acessível na amostra |
