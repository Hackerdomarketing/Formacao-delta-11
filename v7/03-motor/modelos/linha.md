# Linha de <nome>-<n> — <X>

Situação: trabalhando | encerrado | espera o dono | BLOQUEIO (só pelo que é do seu território)
Atualizado: <data e hora do aviso, da revisão ou do relato>. Escreva esta linha com a ferramenta de escrever, nunca pelo terminal (a caixa de areia não deixa o terminal gravar em `.delta-11/`). O motor acompanha a atividade enquanto o agente trabalha. Registre aqui os bloqueios que precisam de decisão, a revisão quando for sua tarefa e o resultado ao terminar.

## Leitura da ordem (Construtor, antes do código)
- Palpites de direção, ou `nada falta`:

## Aviso de produto (Construtor, ao terminar ou encerrar)
- O que fiz:
- Como conferi cada item do critério (o que rodei e o que apareceu). Item sem prova vai em "O que ficou sem fazer":
- Onde está (arquivos):
- O que ficou sem fazer:
- O que a esteira respondeu (ENTROU, AGUARDANDO REVISÃO ou RECUSOU, com o motivo):
- Numa mudança que só funciona junta com a de outro território, escreva aqui `Entrego junto:` e os seus arquivos.
- Só o SHIELD: quando um teste que já existe pode mudar, escreva aqui a linha que a esteira mostra, `Aval: <teste> <impressão>`.

## Revisão do código antes da entrega (só o Inspetor)
Toda versão de código passa pelo Inspetor. O pedido da esteira, com a versão e os arquivos, fica em `.delta-11/esteira/revisao/`; o CRONOS o entrega ao Inspetor. O Inspetor recebe o critério e os limites da ordem, lê o código e registra a decisão na própria linha. Uma mudança fora do recorte volta para correção mesmo quando funciona. A aprovação de qualquer outro papel não vale para a esteira.

- Arquivos e versão examinados:
- Critério conferido e prova:
- Achado (arquivo, trecho, efeito e caso que demonstra o defeito):
- Decisão: devolver ao autor para correção ou aprovar a versão examinada.

Para devolver, registre `Devolver para correção: <arquivo>` na sua linha. Mantenha o registro até conferir a correção. Se houver defeito, o autor corrige e devolve o código para nova leitura. Para aprovar, confira a diferença entre as duas versões indicadas pela esteira com `git diff <base> <árvore>`. Registre `Versão aprovada: <base>/<árvore>` na sua linha somente depois de conferir essa diferença.

## Relato (Destruidor e Revisor)
(cada quebra ou achado com onde e como repetir; ou "não consegui quebrar" / "usei sem travar")

No ataque às regras do produto ou ao plano de tarefas (Destruidor):
- Uma linha por item percorrido do roteiro: `Percorri: <endereço> — <o que achei>`. Nas regras, o endereço leva o rótulo (`R5`): cada regra tem a sua linha.
- A contagem: `Percorridos: <quantos> de <quantos>`.
- Um bloco por quebra: `Linha atingida:`, `Caso:` (de 1 a 6), `Como dá errado:`, `Como conferir:`. Sem um desses, é achado.
- `Fora dos seis casos:` o que achou fora deles.
- Nenhuma quebra: "não consegui quebrar", com os itens percorridos acima.

## Avisos
PARA <PAPEL>: <o quê, onde, o que falta>

Se substituir outro Inspetor, leia a devolução original. Depois de conferir a correção na diferença exata, registre na sua linha a versão aprovada e, por arquivo resolvido, `Correção conferida: <linha-original.md> <base>/<árvore> <arquivo>`. Cada devolução conserva sua própria prova.

## Defeito do próprio Delta-11
Achou um defeito do Delta-11 (do motor, das instruções dos agentes ou das regras; não do produto)? Sem parar o trabalho, anote num arquivo novo `.delta-11/registro/defeitos-do-delta-11/<AAAA-MM-DD>-<nome-curto>.md`: `Título:`, `Parte:`, `O que aconteceu:`, `O que prova:`. Sem nome do produto, dado do dono ou segredo.
O time é parte do Delta-11, tanto quanto o motor: o Delta-11 é o motor, as instruções de cada agente e as regras. Quando um agente erra por seguir uma instrução do Delta-11, ou por faltar uma, o defeito é do Delta-11, nunca "descuido do time". Antes de dizer que um agente ignorou uma instrução, releia a página dele: se a ordem não está lá com todas as letras, o defeito é da página.
