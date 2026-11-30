# Leis do processo (para quem mantém o Delta-11)

**Estado:** "roda" = já trava hoje. "ainda não roda" = a conferência por programa ainda não existe; até ela existir, quem mantém o Delta-11 confere à mão e anota, sem alterar regra nem produto. As leis viram programa por último (passo 8 do PRD 2), a primeira é a "Porta única do dono". Religar um agente caído, o motor já faz (o CRONOS troca quem caiu; o ATLAS liga outro CRONOS).

| Lei | O que a conferência olha | Estado |
|---|---|---|
| Um fato, um lugar | Ver "O vigia das regras" em `principios.md` | roda |
| Páginas montadas | Página de papel diferente do que o gerador monta a partir das fontes | roda |
| Ordem das camadas | Abrir uma camada sem o selo da anterior | roda: a trava barra a abertura nova de uma camada cuja anterior não tem selo SELADO |
| Um papel por agente | O mesmo agente em dois papéis na mesma camada, ou dois agentes no mesmo papel conduzindo a mesma camada | roda em parte: cada agente nasce com um só papel (o que a chamada diz) e a trava barra um segundo CRONOS na mesma camada; dois papéis no mesmo agente noutra camada, ainda não |
| Carga | Agente que recebe ao começar mais do que a carga do seu papel; o Selador ou o Destruidor nascendo com mais que um construtor do mesmo trabalho (o limite é o dobro) | roda: a montagem (`montar-agentes.py`) barra a página que passa de `leitura_max`; a carga real ao nascer de cada agente (os tokens do primeiro pedido) é medida por programa (`medidas.py`) e mostrada na página de estado; a comparação entre quem confere e quem constrói ainda não roda (a medição está no plano de testes) |
| Teste guardado | O arquivo do teste das Camadas 1 e 2 aberto por alguém além do Destruidor e do Selador | roda: o mapa dos lugares deixa só o Destruidor e o Selador lerem `.delta-11/teste-guardado/` |
| Sem alterar o produto | Destruidor ou Revisor mudando algo além da própria linha no quadro (e do teste, o Destruidor; e dos seus roteiros em `.rascunho/`) | roda: o mapa dos lugares não deixa o Destruidor nem o Revisor escreverem fora das suas linhas, do teste e de `.rascunho/` |
| Porta única do dono | Mensagem ao dono de outro papel, ou fora dos momentos, das 2 chamadas e dos avisos | roda em parte: a trava barra pergunta, notificação ou aviso na tela do dono vindos de outro papel que não o ATLAS; o "fora dos momentos" ainda não roda |
| Pausa | Trabalho rodando numa decisão que o dono pausou | roda: a trava barra tudo menos a leitura, o ATLAS, o SCOUT e a linha de cada um com o projeto pausado |
| Tamanhos | Luz, regras do produto, arquivo de estado, aviso de produto, aviso ou brief acima de `valores.md` | roda em parte: a conferência por programa dá FALTA na Luz, nas regras do produto e no brief acima do limite; o arquivo de estado e o aviso ainda não |
| Sem "depois" | Palavra proibida no arquivo de estado, no quadro, no registro do projeto ou num selo | roda como aviso: a conferência por programa aponta a palavra; não bloqueia o selo (não é um dos seis casos) |
| Luz selada | Luz alterada sem a resposta do dono | roda: com a Camada 1 selada, a trava só deixa escrever a Luz numa reabertura da Camada 1 ainda aberta |
| Vigia de saúde | Agente caído ou travado sem ser substituído; aviso a um papel que dorme sem acordá-lo; com a conversa fechada, a queda que não chega ao dono | roda: na conversa, o relógio e o aviso de abertura; fora dela, o vigia de fora (`vigia-de-fora.py`), que o computador roda a cada `vigia_de_fora_intervalo`, avisa o dono por dois canais, a notificação e a página de estado aberta na tela (`.delta-11/estado.html`), cada fato só na primeira vez que o vê; a espera do dono só com a conversa do ATLAS parada; só roda o motor que o instalador pôs (a impressão dos ganchos); não religa nada (quem religa é o ATLAS) |
| Pulso | Lei do processo sem teste que a provoca, ou cujo teste não travou | ainda não roda |
| Sinal de vida | Vigia de saúde ou monitor que para de dar sinal sem avisar por outro canal | roda para o vigia de fora: o aviso de abertura diz ao ATLAS quando ele parou de dar sinal ou não está ligado |
| Paralelo | Mais agentes trabalhando ao mesmo tempo do que `paralelo_max` | roda: a trava barra a chamada de mais um agente quando o quadro de uma camada aberta já tem `paralelo_max` linhas trabalhando |

**Fica com o Selador, por ser julgamento e não conferência automática:** a prova de cada critério e o decidido não fazer.
