# Plano de tarefas de <X> (do CRONOS)

Preencha de cima para baixo, antes do primeiro brief. Uma linha por item: o detalhe vai no brief. Regra escrita noutro arquivo entra pelo endereço, nunca copiada. Nada fica em branco: o que não se aplica leva `não se aplica` e o motivo.

## 1. Resultado
- **Vai existir e funcionar até <dia e hora>:** (uma frase; o critério inteiro fica em `abertura.md`)
- **Como se prova:** (o que alguém faz e o que vê acontecer)
- **Fica fora desta camada:** (o trabalho vizinho que alguém poderia fazer por engano)
- **Já existe e será usado, não refeito:** (o quê e o endereço)
- **Não pode mudar:** (o que já funciona, e o teste ou a tela que mostra)

## 2. Marcos
(Comece no resultado e pergunte "antes disso, o que precisa existir?" até chegar ao que já existe. Cada marco se confere sozinho.)

| Marco | Como se prova | Quem faz | Recebe o quê, de quem | Quem aprova | Até quando | Quem espera | Tipo |
|---|---|---|---|---|---|---|---|

Tipo: `em fila` | `independente` | `por tentativa`.
A fila mais longa: (os marcos que esperam um pelo outro; é o tempo mínimo da camada)

## 3. Combinados entre as partes
(Um por ponto em que uma parte usa o que outra faz: nome e formato do dado, o que acontece no erro, unidade, arredondamento, horário. O dono escreve o combinado e responde por ele.)

| Combinado | Entre quem | O que ficou acertado e onde está escrito | Dono | Como se prova o encaixe |
|---|---|---|---|---|

## 4. Time
| Papel | Quantos | Por quê |
|---|---|---|

## 5. Tarefas
(Onda 1: o que não espera ninguém. Onda seguinte: o que só espera o que já entrou. Na mesma onda, dois agentes nunca mexem no mesmo arquivo. Cada linha vira um brief com o mesmo nome.)

| Onda | Brief | O que tem de existir | Marco | Arquivos que cria ou altera | Depende de | Até quando | Como se prova |
|---|---|---|---|---|---|---|---|

## 6. Decisões
(Releia as tarefas procurando "definir", "escolher", "decidir", "priorizar" e "selecionar".)

| Decisão | De quem é | O que ficou decidido | Por quê, ou onde está escrito | Briefs que dependem |
|---|---|---|---|---|

De quem é: `já tomada` (copie com o endereço) | `do CRONOS` (organização do trabalho) | `do dono` (muda o que ele ou o cliente dele vê, e a Luz não responde). A do dono leva a sua recomendação e fica `à espera do dono` até a resposta. Vão todas juntas, pelo ATLAS.

## 7. Peças e acessos
(Nunca escreva senha nem chave: só o nome e onde está guardada.)

| O que é | Briefs que usam | Onde está | Quem testou, quando e o que respondeu |
|---|---|---|---|

## 8. Conferência antes do primeiro brief
- [ ] Todo marco tem quem faz, até quando e como se prova.
- [ ] Toda tarefa leva a um marco, e todo marco tem tarefa.
- [ ] Toda regra do produto que esta camada cumpre tem tarefa, e toda tarefa serve a uma regra ou a um marco.
- [ ] Toda linha herdada dos estados anteriores que vale para esta camada virou tarefa, decisão ou "Fica fora desta camada".
- [ ] Nenhum arquivo está em duas tarefas da mesma onda.
- [ ] Todo ponto em que uma parte usa a outra tem combinado, e todo combinado tem dono.
- [ ] Nenhuma linha contradiz a Luz, as regras do produto ou outra linha.
- [ ] Nenhuma palavra vaga ("rápido", "grande", "bonito") sem número ou exemplo.
- [ ] Nenhuma decisão `à espera do dono` num brief que vai sair.
- [ ] Toda peça e todo acesso dos briefs que vão sair foi testado.

O item que falha segura só as tarefas que ele atinge.

**O que esta camada herda:** (do "Decidido não fazer" e do "Para a próxima camada" dos estados de todas as camadas anteriores. Uma linha por item que vale para esta camada, com o arquivo e o título de onde veio, nunca o número da linha. Vale primeiro a Luz e as emendas, depois as regras do produto, depois o estado mais novo. O que tira algo da Luz não se decide aqui: vai ao ATLAS, para o dono. Nenhum item: uma linha com `nada a herdar` e os estados lidos.)

| Item herdado | De onde (arquivo e título) | Destino nesta camada |
|---|---|---|

Destino: `tarefa` (qual) | `decisão` (qual) | `fica fora desta camada` | `vencido` (o que o venceu) | `ao ATLAS`.

**O ataque:** (um Destruidor novo tenta quebrar este plano antes de qualquer decisão ir ao dono e do primeiro brief; na Camada 2, outro ataca antes as regras do produto. Como: `.delta-11/motor/modelos/preparacao-da-camada.md`, "O ataque". O relato dele, com uma linha por item percorrido, fica na linha dele em `linhas/`. Aqui entram a contagem e uma linha por quebra ou achado; se nada quebrou, uma linha com `não consegui quebrar`.)

Itens percorridos: nas regras do produto, _ de _; no plano de tarefas, _ de _.

| Quem atacou | O quê (regras ou plano) e a linha atingida | Caso (1 a 6, `achado` ou `fora dos seis`) | Como dá errado | Destino | Reconferido |
|---|---|---|---|---|---|

Destino: `consertado` (onde) | `pergunta ao dono` | `recusado` (o motivo). Confira na linha citada antes de aceitar ou recusar. Nenhum brief atingido sai com quebra sem destino.
Reconferido: a linha mudada e toda linha que cita a mesma parte, o mesmo dado ou o mesmo termo.

## 9. O que mudou depois do começo
(Decisão nova, descoberta, desvio, tarefa que entrou ou saiu. Quem assumir a camada continua por aqui e pelo quadro.)

| Quando | O que mudou ou se descobriu | Prova | Briefs atingidos | O que o CRONOS fez |
|---|---|---|---|---|

## Vale para todo tamanho de produto

As nove partes são preenchidas sempre, no produto pequeno, no médio, no grande e no pedido pequeno do dono. Produto menor tem menos linhas, nunca menos partes.

## Do plano para o brief

O CRONOS recorta; o agente nunca precisa abrir o plano para trabalhar.

| No plano | Vai para esta seção do brief |
|---|---|
| Resultado; Até quando; Quem espera | "Por que fazer" |
| O que tem de existir | "O que produzir" |
| Decisões que atingem a tarefa | "O recorte que lhe cabe" |
| Como se prova | "Critério" |
| Peças | "Peças prontas" |
| Depende de; combinados da tarefa, com o dono; acessos testados | "Dependências" |
| Arquivos; Fica fora; Não pode mudar | "Limites" |
| Já existe e será usado | "Anexos", com o endereço |

**Página do ATLAS:** sai das partes 1, 2, 4 e 6.
**Situação de cada brief:** fica só no `quadro.md`. O plano diz o combinado; o quadro diz o andamento.
