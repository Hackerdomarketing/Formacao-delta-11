# Envio de arquivos — arquivo fundo de auditoria

## O que procurar no código
Seguir o arquivo do recebimento até o último uso, inclusive em tarefas de segundo plano e em outros arquivos de código.

- **Tipo:** decisão por extensão ou por `Content-Type` enviado; lista de proibidos; aceitar por um critério e servir por outro; conteúdo válido em dois formatos (poliglota).
- **Nome:** nome original em caminho, chave, comando ou cabeçalho; chave com dado pessoal; caixa de letras e pontos finais tratados de forma diferente pelo sistema de arquivos; nomes reservados; nome mostrado sem escape em tela, registro ou terminal.
- **Extensão:** conferir todas as extensões do nome já decodificado, sem diferenciar maiúsculas (`foto.php.jpg`, `foto.PhP`), incluindo `.phar` e `.user.ini`.
- **Destino:** gravação em pasta servida; extensões executáveis pelo servidor (`.php`, `.phtml`, `.jsp`, `.aspx`, `.cgi`) e arquivos de configuração (`.htaccess`, `web.config`); arquivo enviado sendo importado ou executado; permissão aberta aplicada depois da criação; ligação simbólica já existente no destino.
- **Limites:** arquivo inteiro lido na memória antes de medir; sem teto de quantidade ou de pixels (referência: 40 milhões); limite só no cliente.
- **Duração:** vídeo ou áudio sem teto de duração, lido do próprio arquivo antes de converter: poucos bytes podem ocupar o conversor por horas.
- **Imagem:** original entregue sem regravar (mantém localização e conteúdo anexo); SVG servido da mesma origem.
- **SVG mantido** (o produto precisa dele): higienizador com perfil de SVG, entregue de domínio separado, como anexo ou com `Content-Security-Policy: script-src 'none'`.
- **SVG convertido no servidor:** `<image href="http://169.254.169.254/...">` faz o conversor buscar endereço interno; retirar referências externas antes e converter em processo sem rede.
- **Mídia:** biblioteca ou programa de conversão com todos os formatos ligados (desativar os codificadores perigosos na política do conversor de imagens; falha pública CVE-2016-3714, identificador de vulnerabilidade); conversor de vídeo sem formato de entrada fixo nem lista de protocolos, o que permite a uma lista de reprodução ler arquivos locais ou acessar a rede; processo com rede, segredos ou disco inteiro; sem limite de tempo; fila que repete sem fim o arquivo que derruba o processo.
- **Conversor de imagens (ImageMagick):** partir da política pronta `websafe`: recusar todos os codificadores (`coder rights=none pattern=*`) e liberar só JPEG, PNG, GIF e WEBP.
- Na mesma política: programas auxiliares desligados (`delegate rights=none pattern=*`), sem leitura indireta (`@*`), sem pipe (`|*`), sem `MSL`, `URL` e `VIDEO`; conferir com `magick identify -list policy` (conferido em 26/12/2026; confira na documentação oficial).
- Versão atualizada e conta sem poderes de administrador; lista do que recusar deixa de fora o que não foi listado. Se só redimensiona foto, preferir biblioteca menor (libvips, sharp).
- **Conversor de vídeo (ffmpeg), protocolos:** `-protocol_whitelist file,crypto,data` não protege, porque `file` deixa a lista de reprodução ler `file:///etc/passwd`; usar `-protocol_whitelist pipe -i pipe:0`.
- **Formato forçado:** `-f mov,mp4,m4a,3gp,3g2,mj2` para MP4 e `-f matroska,webm` para WebM, conforme o tipo já conferido pelos bytes; `format_whitelist` é segunda trava (conferido em 26/12/2026; confira na documentação oficial).
- Comando de referência: `timeout 120 ffmpeg -nostdin -protocol_whitelist pipe -f mov,mp4,m4a,3gp,3g2,mj2 -i pipe:0 ... < arquivo`.
- **MP4 com índice (`moov`) no fim** falha por `pipe`, que não volta no arquivo: usar `-protocol_whitelist fd -f ... -i fd:` com o temporário como entrada padrão, ou `file` sozinho, no processo isolado.
- Procurar quem liberou todos os protocolos para "consertar" vídeo de celular que falhava.
- **Formatos que apontam para fora:** além de `.m3u8`, recusar DASH (`.mpd`), `concat`/ffconcat e legenda externa; aceitar só `mp4`, `mov`, `webm`, `mkv`.
- Opções de leitura no valor seguro: `enable_drefs` e `use_absolute_path` desligados, `concat` com `safe=1`; HLS próprio com `allowed_extensions` restrito e `extension_picky` ligado.
- Quem compila o ffmpeg: `--disable-demuxer=hls`, `--disable-demuxer=concat`, `--disable-protocols` com `--enable-protocol=pipe` (e `fd` se usar); quem não compila confere com `ffmpeg -demuxers` e `ffmpeg -protocols`.
- **Compactado:** `extractAll` sem conferir itens; conferência por prefixo sem separador; ligações simbólicas ou rígidas; modo e dono do item respeitados; teto baseado no tamanho declarado; sem teto de itens, de bytes totais (referência: 200 MB), de itens (1000) e de razão (100:1); aninhados. Documentos de escritório e pacotes também são compactados: a biblioteca que os abre precisa dos mesmos tetos. O gasto de memória passa do tamanho expandido: cada caractere pode ocupar até 4 bytes, e cada célula ou elemento vira um objeto (uma biblioteca de planilhas declara cerca de 50 vezes o tamanho do arquivo). Teto conferido só depois de carregar tudo não protege: ler em partes e contar.
- **Documentos:** formatos com macro (`.docm`, `.xlsm`, `.pptm`, `.xlsb`, antigos `.doc`, `.xls`, `.ppt`); PDF com script, ação de abrir programa ou anexo; XML interno com entidades externas.
- **Documento sem macro:** ligação externa (modelo puxado de fora) e objeto embutido (OLE); neutralizar desmontando e reconstruindo, ou convertendo PDF em imagens ou PDF achatado, em processo isolado.
- Quando o envio é comprovante ou documento para alguém conferir, aceitar só PDF, JPG e PNG.
- **Erros de desenho:** antivírus como única proteção; conversão de vídeo ou imagem dentro da requisição; arquivo aberto localmente tratado como confiável.
- **Entrega:** sem conferência de dono antes de assinar o endereço; identificador previsível; validade longa; endereço registrado em log; balde público ou listável; CORS com `*`; envio direto ao balde sem faixa de tamanho e tipo na política; arquivo nunca conferido depois do envio direto; falta de prazo para apagar temporários e órfãos.
- **Balde:** trava de acesso público ligada na conta inteira (e na organização, se houver várias contas), além de cada balde; exceção só com justificativa escrita.
- No S3 a trava da conta vence a do balde aberta; a opção de dono `Bucket owner enforced` desliga as listas antigas (ACL), padrão dos baldes novos: conferir os antigos (conferido em 26/12/2026; confira na documentação oficial).
- Recusa de conexão sem cifra na política do próprio balde (no S3, `aws:SecureTransport`), não só no aplicativo (conferido em 26/12/2026; confira na documentação oficial).
- Registro de quem leu e gravou cada arquivo ligado no balde com dado pessoal ou documento, guardado em balde separado, de outra conta ou projeto.
- Ciclo de vida: abortar envio em partes incompleto, expirar versões antigas, e toda regra de expiração com filtro de pasta; regra sem filtro apaga o balde inteiro.
- Cifra em repouso no balde principal e alarme de pico de falhas de conversão: ver os fundos de publicação e de cópia de segurança.
- **Conteúdo pago:** o servidor decide o acesso; restrição por domínio de origem é fraca; "não listado" não é privado; gravação de tela não se impede.

### Só se o produto vende vídeo
- Vídeo com endereço sem `Expires`, `Signature` ou `token` no HTML (`.mp4`, `.m3u8`); lista HLS assinada com pedaços públicos; endereço não preso a quem assiste ou não renovado a cada vídeo.
- Aula de amostra que recebe o vídeo completo com o tocador parando no meio: a prévia tem de ser um arquivo cortado.
- Restrição de domínio do tocador desligada no fornecedor, ou com `*`, `localhost` ou domínio de teste na lista de produção.
- Rede de entrega do vídeo com `Access-Control-Allow-Origin: *`: só o domínio do curso.
- Marca d'água móvel com a identificação de quem assiste: não impede a cópia, mas mostra de qual conta vazou.
- DRM (Widevine, FairPlay, PlayReady) cifra e licencia só a sessão autorizada; não impede captura de tela nem câmera, e o nível de navegador (L3) é mais fraco.
- Fornecedores (conferido em 26/12/2026; confira na documentação oficial): Vimeo limita a até 50 domínios, conferir no plano; Panda Video confere o domínio pelo navegador e não vale em aplicativo. Panda Video também oferece marca d'água dinâmica com a identificação de quem assiste; conferir se está ligada no plano contratado.
- VTurb tem anti-download por vídeo, que só dificulta e é exclusivo do plano Enterprise; R2 assina de 1 segundo a 7 dias e não assina em domínio próprio.
- Regra geral: ligar a restrição do fornecedor e não contar com ela sozinha; endereço assinado vale como senha de quem o tem.

## Como atacar com o produto ligado
Somente em cópia local, com usuários de teste A e B e arquivos inofensivos com marcadores.
1. Enviar script com extensão e tipo declarado de imagem; tentar acessá-lo e ver como é servido.
2. Enviar página ou SVG com alerta marcador; abrir o endereço logado como outro usuário de teste.
3. Alterar o nome na requisição: `../`, caminho absoluto, `.htaccess`, nome muito longo, mesma grafia com maiúsculas.
4. Enviar arquivo um byte acima do limite, sem declarar o tamanho; observar memória e disco.
5. Enviar imagem de poucos quilobytes com dimensões gigantes.
5b. Enviar vídeo de poucos bytes com horas de duração; enviar SVG e documento apontando para um servidor local marcador e ver se o conversor busca.
6. Gerar planilha e documento de texto pequenos que crescem muito ao abrir e medir o pico de memória do processo. Gerar compactado com item `../marcador`, ligação para fora, muitos itens e alta razão (tamanho moderado, suficiente para passar do teto).
7. Enviar lista de reprodução apontando para um arquivo marcador local e para um servidor local marcador.
7b. Repetir com `.mpd`, arquivo `concat` e legenda externa; enviar `foto.php.jpg`, `foto.PhP` e `.user.ini`.
8. Como B, pedir o arquivo de A trocando o identificador; reutilizar endereço vencido; tentar listar o balde sem credencial.
8b. Vídeo pago: abrir a prévia e o curso sem compra pelas ferramentas do navegador, copiar endereço de pedaço e tocá-lo em outra página.
9. Enviar direto ao armazenamento algo diferente do que foi autorizado.
10. Baixar o resultado e conferir metadados de localização.
11. Em programa local: abrir os mesmos arquivos hostis pelo menu, por linha de comando e por associação de tipo.

## Alarmes falsos comuns
- Extensão usada só para escolher ícone, com o tipo conferido pelo conteúdo em outro ponto.
- Nome original guardado apenas como texto de exibição e escapado.
- Balde público que contém só material do próprio produto, sem envio de usuários.
- Biblioteca de extração que já recusa caminhos externos: confirmar na versão travada e conferir os limites de tamanho, que costumam faltar.
- Endereço assinado curto compartilhável pelo próprio dono: é o desenho.
- Lentidão contida por limite já configurado.
- Restrição de domínio do fornecedor de vídeo fraca sozinha: só é falha se for a única proteção.
- ACL ligada em balde de quem precisa controlar acesso por objeto, com isso escrito.

## Gravidade
- **Crítico:** arquivo enviado é executado pelo servidor; extração grava fora da pasta; arquivos privados acessíveis a qualquer um; conversor lê arquivo local ou alcança rede interna; regra de expiração sem filtro apaga arquivos de clientes.
- **Alto:** tipo não conferido; conteúdo ativo servido na mesma origem (crítico se toma a sessão); nome permite travessia; sem limite de tamanho ou pixels; bomba de compactação derruba o serviço.
- **Médio:** localização mantida em imagens; documento público sem antivírus; conversão pesada dentro da requisição; validade longa de endereço; pedaços de vídeo pago públicos ou prévia com o vídeo inteiro (alto se é o produto vendido); balde sem registro de acesso.
- **Baixo:** sem limpeza de temporários e órfãos; política de ciclo de vida ausente (subir conforme o dado guardado).
