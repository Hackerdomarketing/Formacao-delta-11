# Modelo da Luz do produto

**Produto que já existe** (não nasceu por estas camadas): a Luz é escrita a partir do produto real, com o dono, e diz que ele já existe. As partes primordiais feitas à mão (entrar, cadastro, senha, formulários, pagamento, envio de arquivo, menus e janelas) serão trocadas pelas peças das bibliotecas escolhidas, por garantia; o Arquiteto as lista na abertura da primeira camada.

**A Luz é curta e diz três coisas: para quem, que resultado, e qual a prova de uso; com tela, também a cara do produto.** Quem age, em que ordem e com que autoridade já vem pronto do Delta-11 (as regras do time e o motor); não se redecide na Luz. Como o produto se comporta nos casos de detalhe (ordem, acentos, arquivo estragado, mensagens) é das regras do produto, na Camada 2.

**O nome que aparece no topo do painel** não é o título da Luz: o ATLAS o escreve curto, numa linha só, em `.delta-11/nome-do-produto.txt`, e trocá-lo depois não reabre a camada.

## A entrada, antes de tudo
O ATLAS começa com: o que a pessoa quer fazer e o resultado; o que dói hoje; o que o dono já tem (contas, listas, conteúdo, ferramentas); e o prazo. Entrada vaga volta ao dono com um exemplo do que serve ("agendar consultas sem telefonema, confirmando por mensagem"; não serve "um app de agenda"). O que o pedido já responde, não se pergunta de novo.

## A conversa
- Perguntas em blocos curtos, em palavras do dia a dia; tudo o que só o dono dá, num bloco só (o guia dos tipos diz o que cada tipo pede).
- **Ver junto com o dono:** o que ele cola na conversa ou solta em `referencias/`, a internet (pesquise você mesmo a referência que ele cita) e, onde o Claude Code as tem, as ferramentas de ver e mexer na tela dele. Olhe o que ele mostrou antes de perguntar de novo.
- **Mexer junto com ele:** na Camada 1, no navegador e nos programas, quando ele pedir; depois do selo dela, só na hora que ele libera (`.delta-11/tela-liberada.md`). Senha, quem digita é ele; pagar, enviar, publicar ou apagar, só com a palavra dele na hora. Ferramenta que não existe naquele computador: diga a ele, em palavras simples, como ligar (`/chrome`; no VSCode, `@browser`), ou peça o print.
- **Amostras, em todo produto com tela:** com os itens 1 a 3 escritos, escreva com o dono o cartão da pergunta e a lista do que o produto faz, e chame o PIXEL apontando a Luz inteira, nunca um resumo; depois, a cada pedido do dono (ajuste, melhoria, coisa a mais ou a menos na escolhida), continue a mesma conversa com ele (SendMessage ao mesmo agente), sem chamá-lo de novo. Ele monta, em `.delta-11/luz/amostras/`, protótipos que funcionam do produto inteiro, com as peças prontas do produto e os dados de mentira: na primeira rodada, entre `direcoes_min` e `direcoes_max`; depois, o que o dono pedir. A direção aprovada é o começo do produto, não um molde. Cada direção parte do sorteio dela e passa pela avaliação de outra conversa do PIXEL, olhando as fotos, antes de chegar ao dono. O jeito, como você prepara e abre, o sorteio, as notas, as rodadas e o que anotar estão no modelo da Experiência ("As direções"). Abra cada uma para o dono ao lado dos produtos que ele admira (item 11); ele escolhe vendo. **Se o dono já chega com o visual decidido** (feito fora do Delta-11), vale uma direção só, a dele montada de verdade, nas condições do modelo da Experiência. Visual só contado, ou que ele ainda não confirmou vendo, não vale: segue a regra de `direcoes_min`. Sem tela, monte você a amostra que ajudar.

## O que a Luz tem (cabe em `brief_max`)
1. **Para quem:** a pessoa e a situação dela.
2. **O resultado:** numa frase, o que ela passa a conseguir; a dor de hoje e o que quer sentir, numa linha.
3. **A prova de uso:** o que a pessoa faz no coração, o resultado que recebe e como reconhece que deu certo, com um exemplo concreto. É o que o dono confere no momento 2. Com tela, ela acontece nas telas da direção escolhida.
4. **O que o produto não é:** os limites que o dono pediu, numa lista curta.
5. **O que é do dono:** o que o produto precisa de fora (contas, credenciais, gasto, conteúdo) e o que ele já tem, entregue ou recusado. Com tela, pergunte também: "quer teste com pessoas do seu público? quem traz?". Com sim, vira item desta lista, que só ele marca ("não fiz" vale); sem resposta, vale a contagem de cliques do teste das telas.
6. **O tipo e o prazo:** o tipo de software, para quem vai a público (onde roda, o time escolhe) e o prazo do dono.
7. **O que, no momento 2, quer dizer "não entrega valor".**
8. **O que o time decide sozinho:** o que o dono autoriza de antemão (contas, gastos até um valor); o resto o time decide pelo resultado da Luz e anota no registro. A cara do produto não entra aqui: é do dono.
9. **O tamanho:** os sinais do modelo do tamanho, cada um com sim ou não.
10. **As palavras do produto,** se houver: até `vocabulario_max` termos que a pessoa usa e que o produto tem de usar igual.
11. **A cara do produto** (com tela): de dois a três produtos que o dono admira e o que roubar de cada um; a direção escolhida (o caminho da amostra) e a resposta ao cartão da pergunta; e, numa frase, quando ele mostraria a tela a um cliente.
    Quando ele trouxe o visual, acrescente duas linhas soltas, começando por estas palavras: `Cara trazida pelo dono: <onde estão os arquivos dele>` e `Confirmada pelo dono: "<o que ele disse ao ver a amostra>"`. A segunda só entra depois que ele viu a amostra funcionando.

A escolha de comandos, arquivos, formatos e o comportamento nos casos de detalhe ficam com quem prepara a Camada 2.
