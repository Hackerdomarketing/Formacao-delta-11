# Base de consulta — Leis do produto

## Onde aplicar a lei

Se a regra vale para toda entrega, coloque a conferência na esteira, no ponto anterior ao efeito que ela protege. Use uma saída de falha que indique o que corrigir. Uma indisponibilidade de serviço deve aparecer como falha de comunicação com o serviço, distinta de uma mudança inválida.

## Serviço de fora

Ao verificar um serviço externo, limite a espera e inicie a conexão quando a conferência for executada. O resultado deve informar qual serviço falhou sem exibir credenciais. Dê ao SHIELD um caso controlado que aciona a lei e um que deve passar.

## Publicação com volta

Combine o alvo da publicação e o caminho de volta antes da troca. Se a checagem de saúde falhar depois da troca, use o caminho de volta e registre o resultado com informação suficiente para identificar a mudança.

## Chaves de serviço

Cada chave chega ao programa pelo ambiente: o `.env` aqui, o cofre na publicação. O modelo `.env.example` lista as variáveis, sem valor. No navegador vai só a chave publicável; a secreta, com poder total sobre o serviço, roda só no servidor. A esteira não leva arquivos de chave (`.env.*`, `*.pem`, `*.key`, `credentials.json`), e o remoto começa privado. O envio conferido, o aval e a chave vazada: `consulta-shield.md`, "Segredos e o GitHub".
