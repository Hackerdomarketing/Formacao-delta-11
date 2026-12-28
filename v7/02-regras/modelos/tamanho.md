# O tamanho do produto e o caminho (o CRONOS mede)

**Quando:** o CRONOS avalia os sinais ao abrir a Camada 1, pela entrada do dono, e a Luz selada guarda o tamanho. Nas outras camadas, a abertura copia o tamanho da Luz, sem medir de novo. Um pedido que acende um sinal novo faz medir de novo: o produto segue pelo caminho maior dali em diante, sem refazer o que já funciona.

## Os sinais (sim ou não)
| Sinal | Sim quando |
|---|---|
| Quem usa | outras pessoas além do dono usam o produto |
| Dinheiro | cobra, paga ou mexe em dinheiro de alguém |
| Dados de outros | guarda dado pessoal de outras pessoas |
| Ação sem volta | apaga dados de outras pessoas ou em massa, envia em massa ou publica em nome do dono (o dono apagar um item dele, confirmando, não conta) |
| Partes | mais de `partes_pequeno_max` |
| De fora | depende de serviço de fora (conta, pagamento, outro sistema) |
| Sempre no ar | precisa rodar sem parar fora do computador do dono |

**Pequeno:** nenhum sinal. **Médio:** até `sinais_medio_max`, sem Dinheiro nem Ação sem volta. **Grande:** Dinheiro, Ação sem volta, ou mais de `sinais_medio_max`.

O CRONOS registra as respostas e o tamanho na abertura. No pequeno e no médio, conduz diretamente. No grande, consulta o ARQUITETO para desenhar o produto e segue conduzindo a execução.

## Os caminhos
| | Pequeno | Médio | Grande |
|---|---|---|---|
| Quem constrói | Na Camada 2, o SHIELD e o BACK (o firmamento) e quem mais o firmamento deste produto pedir. Da Camada 3 em diante, o especialista de cada território em que o produto tem trabalho próprio, cada um no seu (o CRONOS os declara em `.delta-11/regras/enderecos.txt`; num programa de terminal sem tela desenhada, o PIXEL não entra; num site, entram todos). Nenhum Construtor faz o território de outro | Como no pequeno | Como no pequeno; com prazo apertado, mais Construtores: mais de um no mesmo território, cada um numa parte separada do desenho |
| Regras do produto (Camada 2) | Até `regras_pequeno_max`: a estrutura, os casos que o dono vê e as mensagens | Até `brief_max` | Até `brief_max` por parte do desenho |
| Candidatas do coração | Não | Não | Sim |
| Limite de tempo | `pequeno_primeira_versao_max` até a primeira versão; `pequeno_pronto_max` até o fim | `medio_primeira_versao_max`; `medio_pronto_max` | `grande_camada_max` por camada |

## Em todo caminho
- No pequeno, os inimigos da camada vão numa linha da abertura, sem arquivo próprio.
- Abra as sete camadas separadamente. Na conferência de cada camada, chame o Destruidor e os demais papéis previstos no teste do fruto dela. Em todo tamanho, o Destruidor ataca também na preparação (`.delta-11/motor/modelos/preparacao-da-camada.md`).
- O que só o dono dá é pedido antes de construir (o modelo da Luz).
- A esteira é a do motor (o guia dos tipos de software).
- Nunca se corta: voltar atrás com os dados junto, o teste do fluxo principal na esteira, o registro de erros, o dono confirmando ação sem volta.
- O limite conta o trabalho do time, que o relógio do motor mede por quadro; a espera pelo dono e pelo tempo não conta. Para marcar a primeira versão, o CRONOS aponta a entrega aceita, a entrada usada no teste e o resultado que ela produziu para quem usa. Esse resultado deve cumprir ao menos um uso real prometido na Luz. A montagem da estrutura tem seu próprio recibo. O fim é o selo da última camada.
- No freio do tempo, o CRONOS mede de novo e escreve na abertura o limite novo (o tamanho mudou: o do caminho maior; não mudou: o mesmo, contado de agora; registre que o limite falhou); devolva o porquê.
- Camada aberta quando o caminho muda (a medida nova, ou o motor atualizado com camada aberta, que o aviso de abertura conta): ela vira uma reabertura dela no caminho novo (`camada-<N>-r<n>`); o que já entrou fica, e o que estava pela metade (mudança sem entrega, entrega sem fim) volta como brief. A abertura da nova traz, para o CRONOS, a linha `Substitui: <pasta antiga>: marque o quadro dela encerrado (substituída por <nova>) antes de tudo e não volte a ela` (a marca é `REABRA: <nova>`, porque a antiga está aberta). O motor atualizado sem mudar o caminho não abre pasta nova: o que estava pela metade volta como brief na própria camada. Nos dois casos, a abertura diz também `Motor atualizado: tratado`, e o aviso de abertura para de falar da atualização.
- A abertura de cada camada dá o limite que sobra: no pequeno e no médio, o do produto menos o trabalho das camadas já seladas; no grande, `grande_camada_max` (o relógio do motor te dá o de cada quadro).

## A abertura de cada camada diz
O tamanho, a camada e o critério dela; os Construtores (os dos territórios com trabalho próprio no produto); quem confere no passo 5; o limite de tempo; o momento do dono previsto para ela (o 2, no fim do Coração; o 3, no fim da última camada).
