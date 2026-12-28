# Modelo da emenda da Luz

O caderno de emendas é a pasta `.delta-11/luz/emendas/`; cada emenda, um arquivo do ATLAS, `<AAAA-MM-DD>-<nome-curto>.md`, que nunca se apaga. Pedido pequeno, o que cabe no critério da camada aberta e o ajuste com a Camada 1 ainda não selada não são emenda.

```
Data: <AAAA-MM-DD>
Palavras do dono: <o pedido, como ele disse>
Acrescenta: <o critério novo>
Sim do dono: <AAAA-MM-DD HH:MM>
Situação: aberta
Camada mais baixa atingida: <N>
```

- **O texto de `Acrescenta:` ou de `Troca:`** vai inteiro na mesma linha do campo; na linha de baixo, não é lido nem contado.
- **Troca um trecho da Luz:** `Troca: <o critério novo, inteiro>` fica no lugar de `Acrescenta:`, com a linha `Trecho da Luz trocado: <o trecho velho, copiado>`. Se só retira um trecho, escreva `Troca: retirado` e apague-o da Luz.
- **Substitui outra emenda:** `Acrescenta:` e a linha `Emenda substituída: <nome do arquivo>`; se o texto da velha já está na Luz, `Troca:` e `Trecho da Luz trocado:` no lugar de `Acrescenta:`. Com o sim na nova, a velha passa a `Situação: substituída`: fica no caderno, mas deixa de valer.
- **Sim do dono:** a emenda nasce com o campo vazio, à espera do dono; preencha-o só com a hora do sim dele ao trecho novo (e ao velho, na troca), já atacado pelo Destruidor; no não, ele fica vazio, e a `Situação:` vira `recusada`. Sem o sim, ela não vale, e nada se constrói nem se troca por ela.
- **A Luz selada abre** só com a emenda aberta que tem o sim, o `Trecho da Luz trocado:` e a `Camada mais baixa atingida:` já gravada, ou com a Camada 1 reaberta. Troque o trecho logo após gravar a camada: a emenda `feita` já não abre a Luz.
- **Camada mais baixa atingida:** quem a diz é o CRONOS (no grande, o ARQUITETO), depois do sim, e o ATLAS a grava; até a resposta, fica vazia. É a primeira construída sobre o trecho ou sobre a emenda substituída; se nada foi construído, a que vai construir; funcionalidade nova, 5. Já selada, ela reabre; ainda não, o CRONOS leva a emenda aos briefs dela.
- **Só palavras trocadas** (frase, vocabulário, emoção): nada reabre. A camada atingida é a aberta, cuja abertura o CRONOS acerta; sem camada aberta, é a última selada: o ATLAS a grava sozinho, junto com o sim, e basta trocar a Luz.
- **Situação:** `aberta`; `feita`, quando o que ela pede está construído e selado (só palavras: quando foram trocadas); `substituída`; `recusada`, quando o dono diz não: o ATLAS a marca, com o sim vazio, e ela fica no caderno sem valer para nada nem contar palavras; só ele a lê. Só a aberta com o sim do dono vence a Luz.
- **Conta das palavras,** refeita sempre que a Luz ou o caderno muda: some as da Luz e as das emendas feitas que trazem `Acrescenta:` e não têm `Entrou na Luz:`. Passou de `luz_max`: corte na hora o que não diz para quem é, que resultado dá ou como se prova (com a Luz fechada, por emenda de troca).
- **A Camada 1 reabriu:** o ATLAS põe na Luz as emendas feitas que ainda não estão nela, e cada feita ganha a linha `Entrou na Luz: <AAAA-MM-DD>`.
- **Linhas `Pedido novo:` no fim da Luz** (produto antigo) valem como estão. Na primeira emenda que ajusta a Luz, mostre-as ao dono junto e passe cada uma da Luz a uma emenda (`feita`, se já construída).
