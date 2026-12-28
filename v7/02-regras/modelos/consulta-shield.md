# Base de consulta — Contratos, pulsos e provas

## Um contrato, dois lados

Escolha entradas que representem o caso comum, um limite e uma recusa. Prove que quem oferece e quem consome concordam sobre o que sai, inclusive após falha. Em acesso por registro, inclua uma conta autorizada e outra sem acesso conforme o contrato.

## O pulso da lei

Monte um caso que atravesse o ponto real protegido. Provoque a condição proibida e confira a recusa, o motivo e a ausência do efeito. Rode também o vizinho permitido para provar que a fronteira preserva a ação legítima.

## O fruto

No fluxo principal, observe o resultado que a própria pessoa consegue ver ou usar. Ao escolher a prova de uma repetição ou falha, confira o estado final além da mensagem. Mantenha dados e serviços de ensaio controlados para reproduzir a causa.

O teste de ponta a ponta de uma funcionalidade mora na pasta dela, num arquivo que o `testar:` roda (na equipe, o `testar-pasta:` também): entra por uma entrada do produto (o endereço da tela, o comando, a rota) e confere o resultado prometido. Arquivo que nenhum comando roda não é prova.

## O tempo

A máquina do produto roda vários agentes ao mesmo tempo, e tudo fica mais lento. Uma prova que depende de milésimos, ou de um prazo apertado, falha sem defeito nenhum: espere pelo estado que a pessoa veria, nunca por um número de milissegundos, e deixe os prazos folgados da base como estão.

## Segredos e o GitHub

- Um segredo (chave de serviço, senha, token) mora no cofre ou no `.env`, nunca num arquivo que vai ao git. O código busca o valor no ambiente, e no `.env.example` ficam as variáveis sem valor. Os testes usam as chaves de teste do serviço, nunca as de produção.
- A esteira confere cada entrega e, antes de todo envio ao GitHub, tudo o que ainda não está lá (no primeiro envio, o histórico inteiro). Achando segredo, nada sobe, e a mensagem diz o arquivo, a linha, o tipo e a impressão, nunca o segredo.
- Se o segredo já está num commit, ele conta como vazado: o ATLAS conta ao dono, e a chave é trocada no serviço, já. Só depois da troca escreva `Aval: <arquivo> <impressão>` na sua linha; o próximo envio sobe. O aval nunca substitui a troca.
- Um falso alarme (um texto de exemplo que parece chave) se libera do mesmo jeito, com o aval para o conteúdo exato.
- O repositório do produto nasce privado. Antes de torná-lo público, o ATLAS avisa o dono: a proteção grátis do GitHub contra segredos enviados só vale em repositório público, e o que foi público uma vez pode ter sido copiado.
- Chave publicável (feita para ir ao navegador, como a `anon` de um banco com acesso por registro) pode aparecer no código do app; a secreta, que passa por cima do acesso por registro, nunca sai do servidor.
