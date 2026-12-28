# Publicação e infraestrutura — arquivo fundo de auditoria

Um arquivo de configuração não prova exposição viva: descubra qual ambiente o usa e o que o sobrepõe. O que depende do painel do provedor é "precisa de validação".

Os blocos com título "só se o produto ..." valem apenas quando o produto usa aquela peça; se não usa, pule o bloco inteiro.

## O que procurar no código

**Configuração final**
- Valores de desenvolvimento, variáveis, opções de linha de comando e camadas por região que desligam autenticação, cifra, isolamento ou auditoria. Monte a configuração final de cada ambiente, não só a base.
- Depuração ligada, erro detalhado, listagem de pasta, cópias e pasta de controle de versão servidas; rota de métricas ou diagnóstico pública.
- Falha ao obter credencial que cai num modo menos seguro.
- Restauração, clone ou reinstalação que traz de volta a senha de fábrica ou reabre a tela de instalação; contas, rotas e conteúdo de exemplo no que é publicado.
- Modelo, imagem congelada ou processo pré-aquecido criado antes dos segredos: ao retomar, novo gerador aleatório, credenciais novas, regras atuais e pasta temporária vazia.

**Cabeçalhos**
- Sem `Referrer-Policy: strict-origin-when-cross-origin` e sem `Permissions-Policy` desligando o que não se usa, como `camera=(), microphone=(), geolocation=()`.
- Cabeçalho `X-Powered-By` presente (no Express, desligue-o) ou versão no `Server` (no nginx, `server_tokens` vem ligado; use `off`). Conferido em 2026-12-26; confira na documentação oficial.
- Cabeçalho de transporte estrito: `max-age=63072000`; `includeSubDomains` e `preload` só quando todo subdomínio já tem HTTPS, conferindo em `hstspreload.org` antes.

**Rede**
- Porta de banco ou administração aberta para qualquer origem, nas duas versões do protocolo de internet; motor de contêineres exposto sem cifra.
- Serviço interno confiando em cabeçalho de identidade ou endereço que só a borda deveria definir, alcançável por porta alternativa, endereço padrão de hospedagem ou pré-visualização.
- Caminhos que pulam a camada de autenticação por regra de rota ou de arquivo estático; origem acessível por fora da borda; cache da borda ignorando "privado" ou "não guardar". Cache da própria aplicação (página gerada, função memorizada, consulta) segue a mesma regra: tudo o que a resposta leu entra na chave ou sai do pedido.
- Busca de endereço do usuário alcançando o serviço interno de credenciais da nuvem.
- Registro de nome de domínio apontando para recurso que não existe mais (tomável por outro); nome de armazenamento ou de pacote liberado e ainda referenciado.
- Banco e serviços internos em sub-rede privada sem rota para a internet; só o balanceador fica na pública, e o banco aceita só o grupo de segurança da aplicação.
- Endereço da origem achável no histórico de nomes ou em certificados antigos: o bloqueio de rede da origem aceita só a faixa de endereços da borda.
- Filtro da borda (firewall de aplicação, WAF) desligado, ou preso no modo que só conta: esse modo serve para ajustar e tem data para acabar.
- Regras gerenciadas (OWASP CRS) em nível alto bloqueando sem ajuste prévio com tráfego real no modo que só conta.
- Acesso administrativo por porta aberta à internet, em vez de canal sem porta de entrada, VPN ou máquina de salto com lista de endereços.
- Mesmo endereço de saída (NAT) para produção e teste: o parceiro que libera produção acaba liberando teste também.
- Ligação entre redes (peering) com `0.0.0.0/0` ou faixas inteiras entre produção e o que não é produção.
- Registro do tráfego de rede (flow logs) ausente; quando existe, pega todo o tráfego, grava em destino protegido e tem prazo de retenção.
- Nome reverso do endereço (DNS reverso) usado como identidade de quem conecta: qualquer um define o reverso do próprio endereço.
- Resolvedor que aceita resposta sem conferir identificador imprevisível, origem e pergunta, ou guarda registro de outra zona; sufixo de busca que manda nome interno para fora; nem apelido (CNAME) que aponte nome interno para domínio de fora.
- Servidor padrão (o primeiro, sem nome) que atende nome desconhecido em vez de recusar.
- Exceções do intermediário de saída que comparam nome sem normalizar, esquecem IPv6 ou portas, ou caem para saída direta quando ele está fora; fila, função e região seguem a mesma regra.
- Faixas de VPN sobrepostas, não presas à chave do par ou sem filtro das rotas recebidas; troca de chave ou reconexão sem reaplicar a regra.
- Chave do servidor SSH aceita sem lista fixa, também na esteira; chave de acesso sem conta nomeada e sem limite de origem, comando e encaminhamento, também pela máquina de salto.
- Serviço que atende quando o intermediário ou a malha cai, ou por porta alternativa ou de saúde, em vez de recusar.
- Certificado de cliente exigido só na porta principal: confira portas vizinhas e as duas versões do protocolo de internet.
- Certificado dos dois lados (mTLS) entre serviços em que o servidor confere só se há certificado, sem conferir a autoridade e o nome do serviço.

**Domínio e nomes**
- Registro `CAA` ausente ou incompleto: `0 issue` para cada autoridade que a hospedagem usa e `iodef` para receber aviso.
- Domínio de pagamento, entrada ou e-mail sem `DNSSEC`.
- Certificado curinga onde há entrada ou cookie do domínio inteiro; prefira um certificado e uma chave por serviço.
- Sem alerta de certificado novo emitido para o domínio, pela transparência de certificados (por exemplo `crt.sh` ou Cert Spotter).
- Conta do registrador sem segundo fator, trava de transferência ou renovação automática, ou com e-mail de recuperação dentro do próprio domínio.
- Tempo de vida do registro (TTL) de 86400 ou mais onde talvez seja preciso voltar atrás; baixe o TTL antes de qualquer troca.
- Transferência de zona liberada para qualquer um, e não só para os servidores secundários nomeados.

**Cifra**
- Protocolo TLS (segurança da camada de transporte) abaixo de 1.2, cifras quebradas, verificação desligada no cliente, certificado autoassinado, chave privada versionada, renovação manual ou com validade presumida (as validades máximas estão encurtando), trecho interno sem cifra com dado sensível, porta alternativa sem a mesma regra.
- Aplicativo que fixa certificado sem reserva: a troca derruba os usuários.
- Negociação de versão sem autenticação: exija o mínimo dos dois lados; falhou, a conexão fecha e nunca tenta de novo com versão mais fraca.
- STARTTLS recusado que segue em texto aberto em vez de encerrar a conexão.
- Dados iniciais do TLS 1.3 (early data) aceitos para operação que não é segura repetir.
- Cifras fora da lista intermediária atual da Mozilla (versão 6.0); em hospedagem gerenciada, confira o que o painel permite. Conferido em 2026-12-26; confira na documentação oficial.
- Chave RSA menor que 2048 bits; prefira ECDSA P-256 ou P-384.
- Sem alerta de vencimento medido de fora, 30 dias ou mais antes; com validade menor que 90 dias, uma fração dela.
- Validade máxima dos certificados: 200 dias a partir de 2026-03-15, 100 dias a partir de 2027-03-15 e 47 dias a partir de 2029-03-15; o reuso da validação cai para 200, 100 e 10 dias nas mesmas datas. Conferido em 2026-12-26; confira na documentação oficial.
- O Let's Encrypt hoje dá 90 dias no perfil padrão, 45 dias no perfil `tlsserver` e cerca de 6 dias no `shortlived`. O padrão cai para 64 dias em 2027-02-10 e para 45 dias em 2028-02-16, e o reuso da validação do domínio cai de 30 dias para 10 dias e depois para 7 horas. Conferido em 2026-12-26; confira na documentação oficial.
- Configuração que depende de OCSP ou de Must-Staple: o Let's Encrypt desligou o OCSP em 2025-08-06 e a revogação agora é por lista (CRL). Conferido em 2026-12-26; confira na documentação oficial. Não peça certificado com Must-Staple nem exija OCSP de autoridade que não o oferece; onde ainda existe, `ssl_stapling` no nginx precisa da diretiva `resolver`.
- Sem plano de revogação ensaiado: como revogar, como os clientes ficam sabendo (CRL, OCSP onde ainda existe) e como reemitir.
- Registro sem a versão do TLS e a cifra de cada conexão: sem ele, não dá para achar os clientes antigos antes de desligar.

**Contêiner e orquestrador**
- Sem usuário definido; modo privilegiado; poderes extras; redes ou pastas do hospedeiro; controle do motor montado; escalada permitida.
- Segredo em argumento ou variável de construção; cópia da pasta inteira sem lista de exclusão; baixar e executar roteiro na construção.
- Papéis com curinga; rótulos que um usuário menor define e que concedem acesso; regra de admissão que não cobre atualização, depuração ou caminho alternativo, ou que libera quando o verificador cai.

**Nuvem e infraestrutura em código**
- Permissão total; armazenamento público; link assinado sem prazo nem escopo; função que confia no corpo do evento como prova de origem; dado de um pedido guardado em memória compartilhada e entregue ao seguinte.
- Estado versionado ou sem cifra; aplicação automática sem revisão; módulo sem versão; diretiva que ignora mudança manual em atributo de segurança.
- Banco, discos, baldes de arquivos e filas sem cifra em repouso; em vários serviços ela só pode ser ligada na criação.
- Confiança dada a outra conta sem conferir conta de origem, público e serviço; cliente sem identificador externo próprio.
- Listar e revisar todo acesso dado a outra conta ou projeto, com o analisador do provedor ligado: na AWS, o analisador de acesso externo do IAM Access Analyzer em cada região usada; no Google Cloud, o Policy Analyzer, com o balde em acesso uniforme (sem ACL), porque o analisador não lê ACL. Conferido em 2026-12-26; confira na documentação oficial.
- Etiqueta ou número de conta vindo do pedido tratado como identidade; permissão da nuvem e permissão do produto são duas conferências separadas.
- Função de evento que não confere assinatura do provedor no envelope, assunto ou inscrição, conta, região e repetição, também em nova tentativa e fila de falhas.
- Registro de imagens, artefatos, registros da esteira, convites de visitante e permissões dadas a aplicativos que não são privados, explícitos e com prazo.
- Ligação (binding) ou nome de objeto escolhido por texto do pedido, em vez de um mapa no servidor pela conta autenticada.
- Serviço atrás de ligação interna que não autoriza a pessoa final a cada chamada; ligação ausente tem de recusar.
- Cada função recebe só as suas ligações; pré-visualização sem ligação a nenhum recurso de produção.

**Esteira e entrega**
- Gatilho privilegiado que baixa e executa o código da contribuição (instalar dependências já executa).
- Título, nome de ramo ou comentário interpolado em comando ou em arquivo de variáveis da esteira.
- Cache ou artefato gravado por tarefa menos confiável e usado por uma privilegiada.
- Confiança da nuvem na esteira sem prender repositório, ramo e ambiente.
- Ferramentas e peças por marcador móvel; instalação que reescreve o travamento; nome de pacote parecido com o verdadeiro; roteiro de pós-instalação em máquina com credenciais.
- Testar uma coisa e publicar outra por nome mutável; assinatura conferida sem conferir quem assinou, versão, plataforma e prazo; extensão que ganha poderes sem nova permissão.
- Pacote publicado com conteúdo que não vem do código revisado.
- Confiança da nuvem na esteira presa ao emissor, público, repositório, ramo ou ambiente protegido e fluxo que chamou, exatos e sem curinga.
- No GitHub, o assunto da credencial temporária tem o formato `repo:OWNER@OWNER-ID/REPO@REPO-ID:ref:refs/heads/BRANCH`; renomear ou transferir também passa para ele. Conferido em 2026-12-26; confira na documentação oficial.
- Permissão padrão da esteira com escrita em tudo. No GitHub, Settings > Actions > General > Workflow permissions. Desde 2023-02-02, nascem restritos a organização nova e o repositório novo de conta pessoal; repositório novo dentro de organização herda o padrão dela, e organização ou repositório anterior a essa data continua com escrita em tudo até alguém mudar. Conferido em 2026-12-26; confira na documentação oficial.
- Contribuição de fora: gatilho `pull_request` roda o código sem segredo; o que escreve ou usa segredo fica num segundo trabalho, por `workflow_run`, que lê o resultado como dado.
- No checkout, `persist-credentials: false`: por padrão a credencial fica guardada para os passos seguintes do trabalho (até a v5 na pasta, em `.git/config`; desde a v6 num arquivo à parte, em `$RUNNER_TEMP`), e qualquer programa que rode depois pode lê-la. Nunca ligar `allow-unsafe-pr-checkout`. Conferido em 2026-12-26; confira na documentação oficial.
- Agente revisor na esteira: a tarefa dele tem só a credencial do modelo; outra tarefa publica o comentário, lendo o texto como dado.
- Máquina própria de esteira (self-hosted) em repositório público ou compartilhada; ela tem de nascer limpa a cada trabalho e não enxergar a rede interna.
- Ramo principal que aceita juntar sem revisão e conferências verdes, envio direto ou forçado, ou com exceção para administrador; `CODEOWNERS` sem cobrir `.github/workflows/` e a infraestrutura.
- Commits sem assinatura no ramo principal, ou ao menos nos arquivos da esteira e no `CODEOWNERS`.
- Publicação feita à mão por SSH em vez de só pela esteira.
- Chave de assinatura em arquivo ou em segredo comum da esteira, em vez de cofre de chaves (KMS ou HSM) que assina sem entregar a chave.

**Servidor de frente e cache (só se o produto tem nginx, Caddy, Envoy, borda com cache ou leitor próprio de HTTP)**
- Chave do cache sem tudo o que a resposta leu: host ou esquema encaminhado, cookie, papel, idioma.
- Cada seletor entra na chave já normalizado e declarado no `Vary`; uma resposta 304 atualiza só a variante validada.
- Parte guardada (resposta 206) respondendo pedido inteiro; partes só se juntam com a mesma codificação e validador forte.
- Engano do cache: `/conta/x.css` ou `/conta;x.css` guardando a página privada como se fosse arquivo estático.
- Pedidos juntados ou conexão reaproveitada entregando a resposta de uma pessoa a outra; depois de erro de tamanho, a conexão tem de fechar.
- Contrabando de pedido: vários `Content-Length`, `Content-Length` junto com `Transfer-Encoding`, nomes de cabeçalho estranhos, cabeçalhos de conexão proibidos ou quebra de linha solta; pedido ambíguo é recusado.
- Tradução de HTTP/2 ou HTTP/3 para HTTP/1: contagem e ordem dos pseudocabeçalhos, campos de conexão, trailers, caracteres de controle e `h2c`; refaça o pedido só dos campos lidos.
- A borda apaga toda grafia do cabeçalho de identidade (maiúsculas, `_` no lugar de `-`, repetido), e o serviço confere uma declaração assinada.
- A proteção de caminho vale para o que o servidor de trás lê: o nginx compara o caminho já decodificado, enquanto o de trás pode ler `%2F` cru.
- Exemplo de fuga: `alias` sem barra no fim deixa `/static../` sair da pasta; teste, sem tratar isso como comportamento documentado.
- No nginx as regras de acesso valem em sequência até a primeira que casa, `satisfy` muda a combinação e `internal` devolve 404. Conferido em 2026-12-26; confira na documentação oficial.
- No Caddy a ordem das diretivas é fixa, salvo dentro de `route`; no Envoy os filtros rodam em ordem, o roteador por último, e podem ser desligados por rota. Conferido em 2026-12-26; confira na documentação oficial.

**Contêineres (só se o produto roda em contêiner)**
- Sem `cap_drop: [ALL]` (Compose) ou `capabilities.drop: ["ALL"]` (Kubernetes); nunca adicionar `ALL`, `SYS_ADMIN`, `NET_ADMIN` ou `SYS_PTRACE` sem justificativa escrita.
- `seccomp=unconfined` ou `apparmor=unconfined`; no Kubernetes, use `seccompProfile: { type: RuntimeDefault }`, porque sem `seccompDefault` o padrão é sem filtro. Conferido em 2026-12-26; confira na documentação oficial.
- Sistema de arquivos raiz gravável: deixe só leitura e use `tmpfs` para o que precisa gravar.
- Imagem final com ferramentas de construção ou dependências de desenvolvimento: construa em etapas, rode `npm prune --omit=dev` e prefira imagem mínima (distroless).
- Etapas que misturam alpine e Debian: as bibliotecas do sistema são diferentes e o programa copiado pode quebrar ou carregar peça errada.
- `.dockerignore` sem o mínimo: `.git`, `.env`, `.env.*`, `*.pem`, `*.key`, `node_modules`, `Dockerfile*`, `docker-compose*.yml`. Copie para a imagem só os caminhos listados (lista de inclusão); a lista de exclusão é a segunda barreira, não a única.
- Segredo da construção só por montagem: `RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci` com `docker build --secret id=npmrc,src=$HOME/.npmrc .`. Conferido em 2026-12-26; confira na documentação oficial.
- `USER` por nome em vez de número, como `USER 65532:65532`: sem número, o orquestrador não consegue provar que não é administrador.
- `chmod 777`, `a+rwx` ou `sudo` dentro da imagem; para dar dono aos arquivos, use `COPY --chown`.
- Sem verificação de saúde: `HEALTHCHECK` na imagem, por exemplo `--interval=30s --timeout=3s --start-period=10s --retries=3` (sem shell, na forma `HEALTHCHECK CMD ["/app/programa", "saude"]`), ou `livenessProbe` e `readinessProbe` no Kubernetes; os números são exemplo.
- Sem limite de processador e memória: `resources.limits` (por exemplo `500m` e `256Mi`) ou o equivalente no Compose.
- Compose com o banco publicando `ports`; a rede do banco deve ser `internal: true`.
- Ferramenta de esteira ou publicação com o controle do motor: use o Docker sem administrador (rootless) ou intermediário que só libera as chamadas necessárias.
- Com `userns-remap` o motor continua rodando como administrador; só o modo rootless tira isso dele. Conferido em 2026-12-26; confira na documentação oficial.
- Imagem base que não vem de publicador oficial ou verificado, ou sem assinatura conferida com `cosign`.
- Sem varredura de falhas conhecidas (`trivy` ou `grype`) na esteira e repetida por agenda; para Dockerfile e Kubernetes, `trivy config .` (o Trivy não tem conferência própria para Docker Compose: nele, conferir à mão os campos de segurança do serviço). Conferido em 2026-12-26; confira na documentação oficial. A varredura barra a esteira com achado alto ou crítico: `trivy image --severity HIGH,CRITICAL --exit-code 1` ou `grype --fail-on high`.
- Resumo fixo (digest) da imagem sem ferramenta que o atualize (Dependabot ou Renovate) e sem reconstrução periódica com `docker build --pull`.

**Só se o produto usa Kubernetes**
- Espaço de nomes sem NetworkPolicy que nega tudo por padrão; teste de um contêiner simples se ele alcança o que não devia.
- Antes, confirme que o plugin de rede do agrupamento aplica NetworkPolicy; sem ele a regra existe e não faz nada. Ao negar a saída, libere a saída para o DNS do agrupamento, senão nada resolve nome. A política vale por espaço de nomes: cada espaço precisa da sua. Conferido em 2026-12-26; confira na documentação oficial.
- Espaço de nomes sem `pod-security.kubernetes.io/enforce: restricted`; o perfil restrito só deixa voltar o poder `NET_BIND_SERVICE`. Conferido em 2026-12-26; confira na documentação oficial.
- `automountServiceAccountToken: false` na conta de serviço e no Pod (`spec`) de todo Pod que não fala com o controle do Kubernetes; quem fala usa conta de serviço própria e mínima. Conferido em 2026-12-26; confira na documentação oficial.
- Papéis com verbos perigosos: `bind`, `escalate`, `impersonate`, criar token, ler segredo ou criar carga; nenhuma ligação a sujeitos de outro espaço ou grupos amplos.
- Regra de admissão que não cobre contêiner de depuração temporário, sub-recursos, todas as versões da API e objetos criados por controladores.
- Quem cria a carga escolhendo conta de serviço mais forte que a sua; token sem público definido que o receptor confira.

**Infraestrutura escrita (só se o produto tem Terraform, OpenTofu ou parecido)**
- Produção fora dos arquivos; produto pequeno sem infraestrutura escrita mantém uma lista escrita do que foi ligado no painel.
- Exceção ao código, como reconciliação desligada ou recurso só referenciado, sem dono e sem data para acabar.
- Variável ou saída com segredo sem `sensitive = true`; mesmo com ela, o valor continua no arquivo de estado. Conferido em 2026-12-26; confira na documentação oficial.
- Estado remoto sem guardar versões e sem cópia em outro lugar.
- Estado sem trava contra duas aplicações ao mesmo tempo; no Terraform 1.11 ou mais novo (a trava existe desde o 1.10) com S3: `use_lockfile = true`. Conferido em 2026-12-26; confira na documentação oficial.
- A trava pela tabela DynamoDB está obsoleta no Terraform e ainda é aceita no OpenTofu. Conferido em 2026-12-26; confira na documentação oficial.
- Provedores sem versão fixa ou sem `.terraform.lock.hcl` no repositório; na esteira, `terraform init -lockfile=readonly`. Conferido em 2026-12-26; confira na documentação oficial.
- Módulo de terceiro não lido em busca de `local-exec` e `remote-exec`, que rodam comandos na máquina que aplica.
- `terraform plan` não publicado no pedido de mudança, ou aplicação que não usa exatamente esse plano salvo.
- Sem `trivy config` ou Checkov bloqueando a esteira com `--exit-code 1`; o tfsec foi absorvido pelo Trivy. Conferido em 2026-12-26; confira na documentação oficial.
- Sem plano periódico, semanal por exemplo, rodado sem aplicar; desvio inesperado dispara alerta.
- Banco e armazenamento das cópias sem `prevent_destroy` e sem `deletion_protection`.

**Só se o produto roda na AWS**
- Cada instância e modelo de lançamento com `http_tokens = "required"` em `metadata_options`; não presuma, e ligue também `--http-tokens-enforced enabled` na conta. Conferido em 2026-12-26; confira na documentação oficial.
- O padrão da conta vale por região e não muda máquinas que já existem. Conferido em 2026-12-26; confira na documentação oficial.
- Na AWS, ponha `http_put_response_hop_limit = 1` de forma explícita e confira na máquina publicada. Não presuma o 1: imagem com `imds-support v2.0` e o padrão da conta podem lançar com 2, que deixa os contêineres alcançarem as credenciais da máquina. Use 2 só quando um contêiner precisa mesmo delas; melhor ainda é dar a ele identidade própria e manter 1. Conferido em 2026-12-26; confira na documentação oficial.
- `aws_flow_log` com `traffic_type = "ALL"`, destino protegido e retenção; a falta do recurso já é o sinal. Conferido em 2026-12-26; confira na documentação oficial.
- Procure `map_public_ip_on_launch = true` e `publicly_accessible = true` fora do balanceador.
- `storage_encrypted` vem falso; no RDS a cifra não liga depois de criado; a cifra padrão de discos é por região e não muda os antigos. Conferido em 2026-12-26; confira na documentação oficial.
- No S3 todo objeto novo é cifrado desde 2023-01-05: confira a chave (SSE-KMS quando preciso) e os objetos antigos. Conferido em 2026-12-26; confira na documentação oficial.
- O Session Manager do Systems Manager dá acesso administrativo sem abrir porta de entrada. Conferido em 2026-12-26; confira na documentação oficial.

**Só se o produto usa Cloudflare (Workers, Pages, túnel)**
- Arquivo estático é servido sem passar pelo código, salvo com `run_worker_first`; no `_routes.json`, `exclude` vence `include`. Pergunte quais caminhos saem sem código. Conferido em 2026-12-26; confira na documentação oficial.
- Regra `skip` do filtro da borda pula as proteções seguintes (limite de pedidos, regras gerenciadas, bots). Nunca a dispare por cabeçalho que o cliente pode mandar, como `X-Forwarded-For`. Para saber se o pedido veio de um Worker, use o campo `cf.worker.upstream_zone`, nunca o cabeçalho `CF-Worker`: a regra roda antes de esse cabeçalho existir. Conferido em 2026-12-26; confira na documentação oficial.
- Worker que busca endereço vindo do usuário sem `global_fetch_strictly_public` em `compatibility_flags`; a opção vale só para o `fetch()` global, não para ligações. Conferido em 2026-12-26; confira na documentação oficial.
- Túnel sem regra final `http_status:404`, com `path` sem `^` e `$`, com `noTLSVerify`, com serviços `tcp`, `ssh`, `rdp` ou `unix` ou rotas privadas sem necessidade. Conferido em 2026-12-26; confira na documentação oficial.
- Desde o cloudflared 2023.9.0 a rota para rede privada funciona sem `warp-routing.enabled`: confira as rotas privadas mesmo sem essa linha. Conferido em 2026-12-26; confira na documentação oficial.
- Modo de cifra `flexible` ou `off` entre borda e origem: o trecho vai sem cifra, e a autenticação da origem pela borda não funciona com eles. Conferido em 2026-12-26; confira na documentação oficial.
- Túnel do Hyperdrive para banco privado aceitando qualquer serviço, sem token de serviço do Access; pelo Workers VPC a conferência é outra. Conferido em 2026-12-26; confira na documentação oficial.
- `--mode` do Vite não muda o `NODE_ENV`: confira o que `import.meta.env.DEV` destrava no pacote construído. Conferido em 2026-12-26; confira na documentação oficial.
- No `wrangler`, `[env.*]` não herda ligações nem variáveis: confira cada ambiente, e nunca ligue a pré-visualização a dados de produção. Conferido em 2026-12-26; confira na documentação oficial.

**Só se o produto deixa o cliente configurar a borda ou registrar nomes**
- Configuração de borda de um cliente que afeta outro, ou pedidos feitos pelo código dele que não são autorizados como dele.
- Funções da borda que mexem na resposta, como inclusão, reescrita e injeção de roteiro, comandadas por texto do usuário.
- Registro de nome, rota ou subdomínio sem prova de posse e regra de conflito; diga o que acontece quando o dono apaga.

**Só se o produto roda código de fora em área confinada**
- Em toda partida, reinício e restauração, monte e confira isolamento, limites, filtro de chamadas do sistema e política antes de executar; qualquer erro aborta.
- Isso vale também para código enviado pelo usuário, não só pelo agente de inteligência artificial.
- Poderes reais da área nunca passam do que foi concedido, ficam presos àquela execução e encolhem na hora quando a concessão diminui.
- Saída de rede da área: rede própria, variáveis de intermediário limpas, nega por padrão e lista conferida por endereço resolvido, nas duas versões e em cada redirecionamento.
- A mesma regra de saída vale quando o hospedeiro busca algo a pedido da área.
- Filtro de chamadas do sistema que nega por padrão, confere a arquitetura e números alternativos e compara o argumento inteiro.
- Poucos dispositivos virtuais; o intermediário recusa método desconhecido e autoriza cada item de um lote.

## Como atacar com o produto ligado

Só em cópia local ou ambiente descartável, com identidades falsas. Nunca sonde endereço de produção nem publique de verdade.
1. Suba a configuração de produção localmente; liste as portas em escuta e de qual interface.
2. Provoque erros e peça caminhos sensíveis; leia corpo e cabeçalhos.
3. Envie cabeçalhos de identidade forjados direto ao serviço, sem passar pela borda.
4. Dentro do contêiner, confira usuário, poderes e gravação.
5. Abra a imagem e o pacote e procure o marcador em todas as camadas.
6. Num repositório de brinquedo, rode a esteira com contribuição e título maliciosos e segredo falso.
7. Ofereça ao atualizador pacote adulterado, antigo e de outra plataforma, de um servidor local.
8. Monte cada ambiente e compare numa tabela porta externa, identidade, vizinhos de rede, segredos montados e recursos; diferença sem dono nem motivo é achado.
9. Compare também a publicação normal com migração, restauração e troca para a reserva.
10. Cache: mande um pedido com cabeçalho de host encaminhado forjado e depois um pedido limpo; veja se o segundo recebe a resposta envenenada.
11. Cache: abra `/conta/x.css` e `/conta;x.css` logado e depois deslogado; a página privada não pode voltar.
12. Mande pedidos ambíguos de tamanho e de versão ao servidor de frente local; cada um tem de ser recusado e a conexão fechada.
13. Entre serviços com certificado dos dois lados, tente conectar sem certificado, com certificado de outra autoridade e com o de outro serviço.
14. De dentro de um contêiner, tente ler as credenciais da máquina pelo serviço de metadados da nuvem.

## Alarmes falsos comuns
- Identificador público ou chave feita para o cliente não é segredo.
- Porta publicada só na própria máquina ou em rede interna.
- Falta de endurecimento extra sem operação que cruze fronteira é recomendação, não falha.
- Plataforma gerenciada cuida do certificado: confira redirecionamento e cabeçalho.
- Dependência antiga sem caminho alcançável no que é entregue.
- Gatilho privilegiado que não executa nada da contribuição.
- Banco gerenciado com endereço público não é falha sozinho quando recusa conexão sem cifra, usa senha longa feita por máquina e tem lista de endereços.
- Plataforma que escolhe as cifras e não deixa mudar: anote como "precisa de validação", não como falha do código.

## Gravidade
- **Crítico:** segredo na imagem, pacote ou registro; código de fora com segredos; banco ou painel aberto à internet; verificação de certificado desligada; contêiner privilegiado exposto.
- **Alto:** processo como administrador; permissão total; peça de terceiro móvel; publicação automática sem aprovação; atualização sem conferir assinatura; chave de assinatura fora de cofre de chaves; área confinada que roda mesmo quando o confinamento falha.
- **Médio:** falta de cabeçalho de transporte estrito; imagem com marcador móvel; saída de rede livre; ambientes dividindo estado; sem `CAA`, sem `DNSSEC` no domínio de pagamento, entrada ou e-mail, ou curinga onde há entrada (precisa de confirmação humana).
- **Baixo:** regras sem descrição, sem inventário de componentes, endurecimento sem caminho de exploração.
