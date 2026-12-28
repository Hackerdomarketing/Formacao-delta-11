# Segredos e chaves — arquivo fundo de auditoria

## O que procurar no código
**Formatos conhecidos (prefixos):**
- Serviços de inteligência artificial: `sk-ant-`, `sk-proj-`, `sk-svcacct-`, `sk-admin-`, `hf_`.
- Pagamento: `sk_live_`, `rk_live_`, `sk_test_`, `whsec_`, `APP_USR-`, `TEST-`, `$aact_`; `pk_live_` é publicável.
- Nuvem: `AKIA` ou `ASIA` mais 16 caracteres, `AIza`, campo `"private_key_id"` em arquivo de conta de serviço, `DefaultEndpointsProtocol=` com `AccountKey=`, `dop_v1_`.
- Repositórios e pacotes: `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`, `github_pat_`, `glpat-`, `npm_`.
- Mensagens, e-mail e telefonia: `xoxb-` e variações, endereços de aviso de conversa, números seguidos de `:AA` (robôs), `SG.`, `xkeysib-`, `key-`, sufixo `-usNN`, `re_`, `SK` mais 32 hexadecimais (na Twilio é identificador; ver "Alarmes falsos").
- Banco: `sb_secret_` (`sb_publishable_` é público); endereço `postgres://` com usuário e senha escritos antes do `@`, idem `mysql`, `mongodb`, `redis`.
- Genéricos: `-----BEGIN ... PRIVATE KEY-----`; nomes como `api_key`, `secret`, `senha`, `password`, `token`, `client_secret` recebendo texto longo; linhas de ambiente com `SERVICE_ROLE`, `CREDENTIAL`, `AUTH_KEY`.
- Ficha assinada no formato JWT (JSON Web Token): decodificar só o conteúdo para ler o papel, sem imprimir. Papel administrador é crítico; anônimo é público por desenho.
- Ficha `eyJ….eyJ….…` no que vai ao ar e que não é a anônima: ler papel, emissor e validade, dizer o que libera e, na dúvida, trocar.
- Arquivos de chave binários (`*.p12`, `*.pfx`, `*.jks`, `*.keystore`) a busca por texto não vê: procurar pelo nome, junto com `*.p8` e `keystore.properties`.

**Onde se esconde:** código atual; arquivo de ambiente rastreado; histórico (`git log --all -p -S`), inclusive ramos; pacote entregue ao usuário; mapas de código-fonte; registros e saída da esteira (`printenv`, `set -x`); instruções `ENV`/`ARG` e camadas de contêiner; arquivos de composição; testes e dados de exemplo; saídas de cadernos; documentação e capturas de tela; estado de infraestrutura; configuração de plataforma; site publicado (`/.env`, `/.git/HEAD`, cópias de banco).
- Regra de ignorar arquivos sem a pasta de arquivos enviados pelos usuários: documento de cliente usado em teste vai ao repositório.
- Histórico de conversa, mensagem ou e-mail com o arquivo de ambiente verdadeiro: o segredo que circulou ali é trocado, e o caminho certo é o cofre.
- Despejo de memória e pacote de suporte de programa que guarda segredo: sem filtro, sem permissão fechada ou sem prazo para apagar, levam a chave junto.

**Sinais indiretos:**
- Variável com prefixo embutido no cliente (`NEXT_PUBLIC_`, `VITE_`, `REACT_APP_`, `PUBLIC_`, `EXPO_PUBLIC_`) guardando segredo.
- Pelo nome, sem ver o valor: prefixo público seguido de `SECRET`, `PRIVATE`, `PASSWORD`, `PASSWD`, `SENHA`, `SK` ou `SERVICE_ROLE` é crítico; `TOKEN`, `KEY` ou `AUTH`, conferir.
- Valor padrão quando a variável falta, sobretudo em chave de assinatura de sessão.
- Chave de assinatura igual em todas as instalações.
- Estado assinado entregue ao navegador: assinatura conferida antes de decodificar e conteúdo em formato só de dados, nunca formato que recria objetos.
- Depois de conferir assinatura, usar só os bytes que o verificador devolveu; nada de reler, remontar ou buscar de novo; campo repetido é recusado.
- Configuração inteira, cabeçalhos ou objeto de erro indo para o registro ou para evento de medição (analytics).
- Registro sem filtro que oculte segredos; `console.log` que sobra no pacote publicado sem verificador de código que o reprove.
- Documento, modelo de texto ou mensagem que recebe a configuração inteira, o ambiente ou um objeto com todos os campos: quem escreve o modelo pede o segredo pelo nome. Endereço secreto (quem o tem entra) conta como chave. Só vale lista fechada de campos; lista de proibidos deixa passar o próximo segredo criado.
- Segredo na barra de endereço; credencial reenviada em redirecionamento para outro destino.
- Credencial mantida ao repetir, reler o endereço ou mudar de protocolo, nome ou porta; inclui cookie, certificado e credencial do intermediário.
- Conexão guardada atendendo outra credencial ou outro destino; assinatura de pedido que não inclui o endereço de destino nem é refeita quando ele muda.
- Contexto de montagem que copia a pasta toda para o pacote.
- Processo filho ou extensão herdando todo o ambiente.
- Ficha de sessão gerada com aleatoriedade fraca; comparação de segredo que não é de tempo constante.
- Link, código ou convite: gerador seguro do sistema, sem semente própria nem resto de divisão; o valor final, depois de cortado, ainda resiste às tentativas permitidas; o tamanho final cobre o prazo de validade e o número de tentativas, e o estado do gerador nunca é copiado quando o processo se divide.
- Chave lida do cofre gravada em arquivo temporário, cache ou cópia em disco, em vez de ficar só na memória do processo.
- Credencial de exemplo ou de teste que ainda funciona em produção.
- Permissão curinga; chave fixa de longa duração na esteira; sem registro de quem leu o cofre.
- A chave que abre o cofre fixa no código.
- Barreira antes de gravar no histórico tão lenta que as pessoas a pulam: ela fica rápida e o resto roda na esteira.
- Repositório sem proteção de envio (push protection) e varredura de segredos ligadas, quando o plano permite; ela é a segunda barreira, nunca a única.
- No GitHub, a proteção de envio em repositório privado só existe com o GitHub Secret Protection, pago e de organização; sem ela, a barreira antes do envio é a única. Conferido em 2026-12-26; confira na documentação oficial.

**Regras de uso da cifra:**
- O que cifrar e onde mora a chave está no fundo `dado-pessoal`; aqui fica como cifrar.
- Cifra escrita à mão, inclusive por inteligência artificial, em vez da função de alto nível de biblioteca mantida e presa a uma versão.
- Proibidos: modo ECB, cifra sem autenticação, vetor inicial fixo, número único (nonce) repetido com a mesma chave, código de autenticação cortado.
- Cliente, campo, finalidade e versão da chave entram como dado associado ao cifrar e assinar; valor copiado para outro cliente ou finalidade não abre.
- Autenticação conferida antes de tirar enchimento, ler ou descompactar; todo erro dá a mesma resposta; segredo nunca é comprimido junto com texto de fora.
- Algoritmo, modo e tamanho de chave saem de lista fechada no servidor, sem MD5, SHA-1 nem chave curta; nada vindo do pedido ou do registro escolhe.
- Chave tirada de senha passa por função de derivação; cifra ou chave ausente, ou erro ao cifrar, decifrar ou conferir assinatura, faz a operação parar; nunca seguir sem a proteção nem gravar aberto.

**Só se o produto usa painel interno pronto ligado ao banco:**
- O painel usa credencial própria, só das tabelas necessárias, de leitura por padrão, atrás do login da equipe; nunca o superusuário do banco.

**Só se o produto usa Next.js:**
- `compiler.removeConsole` no `next.config.js` tira `console.*` do código do produto, não de `node_modules`; com `true` vale em todo ambiente: condicione à produção. Conferido em 2026-12-26; confira na documentação oficial.

**Só se uma peça entrega segredos a outras (injetor, operador, modelo com nome de segredo):**
- A peça confere se quem pediu pode ler aquele segredo exato, e não o busca com a própria identidade ampla.

**Só se o produto usa serviço de chaves da nuvem:**
- Política com quem usa e quais operações; exportação proibida; contexto de cifra obrigatório; cifra nova só na versão ativa; troca e revogação limpam o cache; produção sem emulador nem chave local de reserva.

**Só se o produto usa cofre que cria credencial de banco sob demanda:**
- Usuário de banco criado na hora, com vida de 15 minutos a 1 hora e revogação automática, em vez de senha fixa que vale meses.

**Só se o produto usa infraestrutura escrita (Terraform):**
- Fora do repositório: `*.tfvars` (menos `*.tfvars.example`), `*.tfstate`, `*.tfstate.*` e a pasta `.terraform/`.

**Só se o produto usa contêineres:**
- Segredo entregue como arquivo montado (`/run/secrets/<nome>`) quando o programa lê assim; variável de ambiente aparece na inspeção do contêiner e em despejo.

**Só se o produto usa Kubernetes:**
- Arquivo com `kind: Secret` e `data:` ou `stringData:` preenchidos no repositório é segredo vazado: Base64 não é cifra, e `stringData` é texto puro. Conferido em 2026-12-26; confira na documentação oficial.

**Só se o produto é um aparelho ou tem código próprio de cifra ou de partida:**
- Nenhum desvio, índice de tabela ou laço depende do segredo; o resultado nasce negado, com valor difícil de forjar por falha elétrica, conferido mais de uma vez.

## Como atacar com o produto ligado
Somente em cópia local, com chaves e usuários de teste.
1. Montar o pacote com valores marcadores nas variáveis e procurá-los no resultado, inclusive dentro de pacotes compactados e binários (`strings`).
2. No navegador ou aparelho de teste: inspecionar código carregado, armazenamento local, tráfego e memória em disco.
3. Pedir `/.env`, `/.git/HEAD`, arquivos de cópia e mapas de código ao servidor local.
4. Provocar erros (serviço externo fora do ar, chave inválida, entrada quebrada) e ler registro e resposta.
5. Ligar o modo detalhado e repetir.
6. Com a chave publicável, tentar ler e gravar dados de outro usuário de teste.
7. Escrever um modelo que peça cada configuração pelo nome e procurar o valor marcador no resultado.
8. Remover cada segredo e ver se o programa falha fechado.
9. Varrer o histórico completo; declarar o limite se for parcial.
10. Plantar uma chave fictícia (como `CHAVE-FALSA-SO-PARA-TESTE`) e confirmar que a varredura a pega antes de aceitar "nada achado".
11. Pedir os arquivos esquecidos abaixo (no publicado, só com autorização escrita do dono) e seguir os `.js` carregados depois, pedindo o `.map` de cada um; só é achado se o conteúdo bater:
    - Críticos: `/.env`, `/.env.local`, `/.env.production`, `/.env.development`, `/.env.backup` (linha `NOME=`); `/.git/config` (`[core]`); `/.git/HEAD` (`ref: refs/`); `/.aws/credentials` (`aws_access_key_id`); `/.npmrc` (`_authToken`); `/backup.sql`, `/dump.sql`, `/database.sql`, `/db.sql` (`CREATE TABLE` ou `INSERT INTO`); `/wp-config.php.bak` (`DB_PASSWORD`); `/.vscode/sftp.json` (`"password"`).
    - Altos: `/config.json` com campo de senha ou chave; `/actuator/env` (`propertySources`).
    - Médios: `/server-status`, `/phpinfo.php`. Baixo: `/.DS_Store` (`Bud1`).
12. Cifrar o mesmo valor duas vezes, mudar um byte, copiar o cifrado de um cliente para outro e provocar cada falha: resultados diferentes, recusa, recusa, mesma resposta.
13. Com a credencial do painel interno, tentar apagar tabela e ler tabela não prevista: tem de ser recusado.

Nunca usar uma chave encontrada contra serviço real para "confirmar".

## Alarmes falsos comuns
- Chave publicável por desenho, com regra de acesso ou restrição conferida.
- Textos de exemplo (`exemplo`, `dummy`, `fake`, `xxxx`).
- Referência à variável (`process.env.NOME`, `${NOME}`), não ao valor.
- Arquivo de ambiente local ignorado e nunca gravado no histórico: é o lugar certo.
- Resumo criptográfico ou identificador com cara de chave.
- Endereço esquecido que responde 200 com a página inicial: só é achado se o conteúdo bater com o arquivo pedido.
- Chave `AIza…` do Firebase restrita às APIs do Firebase não é segredo; sem restrição de API, ou com o Gemini liberado, ela gasta na conta do dono. Conferido em 2026-12-26; confira na documentação oficial.
- Twilio: `AC…` (conta) e `SK…` (chave) são identificadores; só abrem a conta com o Auth Token ou o segredo da chave, achados pelo nome da variável. Conferido em 2026-12-26; confira na documentação oficial.
- Mercado Pago: `APP_USR-` está na chave pública e no Access Token secreto (cinco partes, com data e número do vendedor); separar pelo nome da variável e pelo lugar, não pelo prefixo, que nem distingue teste de produção. Conferido em 2026-12-26; confira na documentação oficial.

## Isca de senha (opcional, só a pedido do dono)
- Só quando o dono pedir, e depois de ele dizer qual e-mail lê: o alarme que ninguém lê não protege.
- A isca fica no servidor, de preferência num registro ou num endereço falso; nunca dentro de aplicativo de celular, programa instalado, extensão ou pacote publicado, que vão ao aparelho de qualquer um e disparariam o alarme sem invasão.
- Ferramenta pronta: canarytokens.org (gera a chave falsa e manda o e-mail quando alguém a usa).
- A isca tem formato de chave de fornecedor e o detector a recusaria: registrar o valor exato na lista de liberação, `.delta-11/liberacoes/liberacoes.txt` (fora do cofre, que conta como senha real, e fora do git), com `registrar_liberacao` e o "sim" do dono. A lista guarda a impressão digital do valor e o arquivo onde ele pode estar; nunca libera arquivo, pasta ou tipo de chave, e recusa valor igual a um segredo do cofre ou do `.env`.
- Testar o alarme uma vez na entrega: usar a isca e conferir que o e-mail chegou.

A varredura não vê tudo: pastas de dependências, binários, arquivos grandes e histórico além do limite ficam de fora; dizer o que não foi olhado.

## Gravidade
- **Crítico:** chave secreta no programa entregue, no código, no histórico publicado ou em ambiente rastreado; chave privada; chave administradora de banco ou de pagamento real.
- **Alto:** segredo impresso em registro (crítico se terceiros leem); falta de regra para ignorar arquivos de ambiente; arquivo de exemplo com valor real.
- **Médio:** mapas de código publicados; chave de mapa sem restrição; sem barreira antes de gravar; sem rodízio.
- **Baixo:** chave de teste sem poder sobre dado real (médio se tiver); nomes internos expostos.
- **Informativo:** chave publicável corretamente limitada.
- Chave pública vale pelo que consegue gastar ou ler: `AIza…` só de mapa ou Firebase sem restrição é médio; se libera Gemini ou outra API cobrada, alto a crítico; conserto: uma chave por uso, restrita por site ou aplicativo e por API, e a de inteligência artificial só no servidor.
- Ficha JWT no pacote que não é a anônima nem a de serviço: médio até saber o que libera.
- Arquivo esquecido no site: gravidade conforme a lista do passo 11 de "Como atacar".
