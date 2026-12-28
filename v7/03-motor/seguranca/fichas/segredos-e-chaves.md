# Segredos e chaves

**Vale para:** software com senha, chave, ficha de sessão (token) ou chave privada, inclusive a esteira de publicação. **Não se aplica quando:** o produto não acessa nada protegido nem assina nada.

## Nunca pode faltar
1. Nenhum segredo no código, no histórico de versões, em exemplos, testes ou documentação.
2. Nada secreto é entregue ao aparelho do usuário: página, aplicativo móvel, programa instalado e extensão são públicos para quem os tem.
3. Segredo não aparece em registro (log), mensagem de erro, endereço ou tela.
4. Segredo que vazou é trocado; apagar o texto não resolve.
5. Cada chave tem o mínimo de poder, e ambientes diferentes usam chaves diferentes.
6. Credencial só vai ao servidor para o qual foi emitida: não acompanha redirecionamento nem troca de endereço, protocolo ou porta. Confira o que a biblioteca de rede faz sozinha.

## Como construir
- Ler o segredo de variável de ambiente, do chaveiro do sistema operacional ou de um cofre, conforme o tipo de produto. Faltou segredo: parar com erro claro, sem valor padrão.
- Arquivo local de ambiente fica fora do histórico e do site publicado (`.env`, `.env.*`, exceto `.env.example`, que só tem nomes), assim como `*.pem`, `*.key`, `*.p8`, `*.p12`, `*.jks`, `*.keystore`, `keystore.properties`, arquivos de credenciais, cópias do banco e estado de infraestrutura.
- Cuidado com prefixos de variável que o montador copia para o programa entregue.
- Operação que exige chave secreta passa por um servidor seu; o aparelho usa a sessão do próprio usuário.
- Chave publicável pode ir ao aparelho somente se o serviço limitar o que ela faz (regras de acesso por linha, restrição de domínio).
- Na esteira automática, preferir credencial temporária a chave fixa.
- Documento, modelo de texto ou mensagem que sai para fora só usa campos de lista fechada; configuração que dá acesso (chave, endereço secreto) fica fora.
- Cifra: função pronta de biblioteca mantida, modo autenticado, número único por gravação, contexto (cliente, finalidade) preso; sem chave, parar.
- Rodízio até 90 dias: criar, publicar, revogar.
- Caça automática antes de gravar no histórico e na esteira.

## Como provar
Teste antes: reprova sem a proteção, passa com ela.
- Varredura do código, do histórico e do pacote final não encontra padrão de chave.
- O pacote entregue não contém o valor marcador colocado nas variáveis secretas.
- Erro forçado não mostra o valor marcador no registro nem na resposta.
- Modelo que pede uma configuração secreta pelo nome: recusado, e o valor marcador não sai.
- Sem o segredo, o programa recusa iniciar ou recusa a operação.
- Servidor de teste redireciona para outro endereço ou para `http`: a credencial não chega lá.
- Mesmo valor cifrado duas vezes difere; byte mudado ou valor de outro cliente: recusado.

## Isca de senha (só a pedido do dono)
Só quando o dono pedir e disser qual e-mail lê. A isca fica no servidor, nunca em aplicativo, programa instalado, extensão ou pacote publicado; ferramenta pronta: canarytokens.org. O valor exato vai à lista de liberação (`.delta-11/liberacoes/liberacoes.txt`, com o "sim" do dono). Testar o alarme uma vez na entrega.

## Quando encontrar um segredo
Não repetir o valor: mostrar só o prefixo e os quatro últimos caracteres. Trocar, revogar o antigo, conferir uso e cobrança, só então limpar o histórico. Trocar em serviço real exige autorização do dono.
