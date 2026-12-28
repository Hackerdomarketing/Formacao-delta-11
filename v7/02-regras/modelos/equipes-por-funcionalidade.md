# Equipes por funcionalidade — Camada 5

Na Camada 5, cada funcionalidade da lista fechada (a que vem das Camadas 1 e 2 e das emendas com o sim do dono) tem um quadro e uma equipe só dela, e as equipes trabalham todas ao mesmo tempo. Vale no Claude Code; no Codex, a Camada 5 segue em sequência, no quadro da própria camada.

## Abrir

- Antes da primeira equipe, o CRONOS da camada (ou o ARQUITETO) declara em `.delta-11/regras/enderecos.txt` a linha reservada `funcionalidades <pasta>/`: uma pasta só, a que guarda a pasta de cada funcionalidade. Ela não é território; a mesma pasta pode ter também a sua linha de território.
- O CRONOS da camada conduz todas as equipes: abre o quadro de cada funcionalidade em `.delta-11/quadro/funcionalidade-<nome>/` e chama os Construtores de que ela precisa, de qualquer território. O `<nome>` é o da pasta da funcionalidade: minúsculas sem acento, números e hífen. As equipes saem todas ao mesmo tempo, sem limite de vagas: numa mensagem só, as tarefas de todas elas que não esperam outra.

## A parede

- Quem nasce numa equipe grava só na pasta da funcionalidade e no quadro dela. A primeira linha que o Construtor escreve no quadro diz de que equipe ele é; antes dela, não grava código.
- A entrega de uma equipe leva só arquivos da pasta dela, numa entrega só dela. Com a equipe aberta, ninguém de fora grava nem entrega nessa pasta.
- O que é comum (pontos de ligação da Camada 4, lista de telas, configuração do produto) não é da equipe: quem precisa escreve `PARA CRONOS:` na própria linha; o CRONOS anota o pedido no quadro da camada e chama o dono do território. A equipe segue no que não depende disso.
- Equipe não abre cópia de trabalho: todas trabalham na pasta principal.

## Fechar

- O CRONOS fecha o quadro de cada equipe com `situação: feita`. Fechada, a pasta volta à tabela dos territórios.
- A equipe que fez tela só fecha com a tela aberta e conferida: cada tela nova dela tem a foto em `.delta-11/esteira/capturas/`, tirada pelo teste das telas da esteira na versão que entrou, e o Inspetor aprovou a entrega do fim da funcionalidade com o pedido dizendo `Bateria completa: passou`. Sem como abrir a tela naquele computador (sem a linha `capturas:`, ou no Windows, onde a falha do teste das telas só avisa), a linha da equipe diz isso, e a tela vai à lista do que falta ver no fechamento, no quadro da camada.
- Com todas fechadas, o CRONOS da camada fecha a camada: o SHIELD gera e entrega a lista de telas uma única vez; o Revisor e o Destruidor passam uma única vez, sobre o conjunto; saem as fotos de todas as telas dos manifestos; o dono olha tudo de uma vez. O selo é da camada.
- Defeito achado no fechamento volta à equipe da funcionalidade (o CRONOS reabre o quadro dela) ou ao dono do que é comum; consertado, o Revisor e o Destruidor repassam só o que mudou.
