# Mapa de ameaças — arquivo fundo de auditoria

## O que procurar no código

Confronte o mapa com o código; o mapa é afirmação, não prova.

**Reconhecimento.** Identifique produto, usuários e tecnologias. Liste as entradas reais: rotas, chamadas remotas e filas, arquivos, linha de comando, ambiente e configuração, plugins, dependências, esteira, eventos de nuvem, contexto e argumentos de ferramentas de modelo, links e telas embutidas, comunicação local. Siga cada uma pelas transformações e cópias (cache, índice, exportação, registro) até o destino. Anote atores e a autoridade de cada um, a autorização por recurso, a revogação, a recuperação e os caminhos reserva.

**Divergências.**
- Entrada no código e ausente no mapa.
- Controle prometido que não existe, ou existe num caminho e não no irmão.
- Ator descrito como confiável que na prática é anônimo.
- Parte declarada "não publicada" que entra no pacote.
- Frases da documentação com "sempre", "nunca", "só", "deve": confira em todo caminho.
- Fronteira em que um componente presume o que o outro não garante.

**Categorias para varrer cada entrada.** Identidade falsa; adulteração; negação de autoria; vazamento; indisponibilidade e custo; elevação de privilégio. Acrescente: abuso de regra de negócio, cadeia de dependências, injeção de instruções em modelo de inteligência artificial, privacidade.

**Isolamento e segredos.** Identificador do cliente vindo da sessão e presente em toda consulta, chave de cache, arquivo e tarefa. Segredos fora do código e com caminho de troca.

**Fatos fora do código.** Cabeçalhos definidos por intermediários, canais internos, modelo de permissões e tokens, regras de gravidade em sistemas compartilhados. Sem resposta do dono, o achado que dependa deles fica em "validação humana". A forma de publicação também não se adivinha.

**Dinheiro.** Preço só no servidor, limite de cupom sem corrida, acesso liberado só por aviso assinado e sem repetição.

**O documento do mapa.**
- Regra sem o arquivo e a função que a impõe não se confere: aponte; cinco regras firmes valem mais que vinte vagas.
- Caminho citado no mapa que já não existe; arquivo mudado que não pertence a nenhuma entrada do mapa.
- Mudança de agente gravada por cima do mapa que o dono revisou: compare com a versão anterior; risco aceito ou fato do dono sumido é divergência.
- Entrada renumerada ou apagada em vez de ficar "aposentada": um achado antigo passa a apontar para a regra errada.
- Nome interno de máquina ou nome de cliente escrito no mapa: aponte, porque entrega alvos e clientes a quem lê o documento.
- Ao fim da auditoria, aviso fechado como "não vou agir" e regra que faltava voltam ao mapa, com motivo, para a seguinte não reabrir.

**Só se o produto é uma biblioteca.** Separe os parâmetros que recebem dado de fora dos que são escolha de quem usa a biblioteca; só os primeiros são entrada hostil.

## Como atacar com o produto ligado

Só em cópia local, com dados de teste.

1. Para cada desastre temido, escreva um teste que tente causá-lo pela entrada mais fraca.
2. Para cada fronteira, envie o que o lado de dentro presume que nunca chega: vazio, repetido, vencido, revogado, fora de ordem, acima do limite.
3. Chame cada entrada não listada no mapa sem identidade.
4. Derrube uma dependência e veja se o produto nega ou libera.
5. Compare a lista de rotas do programa em execução com a do mapa.
6. Prova por classe: memória, os bytes lidos ou escritos; queda, um pedido anônimo que para o serviço; permissão, pedido, remetente e caminho até a operação.

## Alarmes falsos comuns

- Categoria sem entrada que a alcance não é ameaça.
- Risco aceito por escrito pelo dono, com motivo, não se repete; defeito grave com prova forte se relata mesmo assim.
- Tipo de aviso que o dono sempre fecha, com motivo, não se repete; a lista nunca cala falha grave nem achado já confirmado.
- Controle feito pela plataforma e não visível no repositório é fato a confirmar, não ausência confirmada.
- Falta de boa prática sem caminho de ataque é recomendação.
- Mapa desatualizado é problema de documento; só vira falha se houver caminho no código.

## Gravidade

- **Crítico:** um desastre temido alcançável por anônimo, como ler todos os dados ou tomar qualquer conta.
- **Alto:** um controle do mapa totalmente derrotado, como um cliente ler outro.
- **Médio:** controle apenas enfraquecido, alcance limitado ou precondição rara; decisão cara ainda em aberto com construção já começada.
- **Baixo:** imprecisão sem efeito direto, como ator ou entrada interna mal descritos.
- Sem dano concreto descrito, baixe o nível.
