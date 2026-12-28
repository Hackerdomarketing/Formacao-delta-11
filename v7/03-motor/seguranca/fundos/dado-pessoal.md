# Dado pessoal — arquivo fundo de auditoria

Referência: LGPD (Lei Geral de Proteção de Dados, Lei 13.709/2018). Interpretação jurídica e prazos regulatórios pedem confirmação humana na fonte oficial.

## O que procurar no código

**Coleta**
- Campos de formulário, colunas e propriedades de evento (CPF [Cadastro de Pessoas Físicas], nascimento, endereço, renda, foto, saúde) sem uso que os justifique (art. 6º, III). Siga cada campo até alguém que o leia.
- Base legal não registrada (art. 7º). Legítimo interesse sem avaliação escrita (art. 10) ou usado para dado sensível, o que o art. 11 não permite.
- Consentimento como base de tudo: entrega e login cabem em contrato, nota fiscal em obrigação legal, antifraude em legítimo interesse; revogar não pode quebrar a entrega.
- Criança sem consentimento do responsável (art. 14): procure idade, escola, público infantil.
- Endereço IP, código de cookie, código de anúncio e histórico de compra tratados como anônimos: levam à pessoa e entram no inventário, na exclusão e no aviso.
- Inventário sem a origem de cada dado (tela, arquivo, integração, importação), além de destino, motivo e prazo.
- Campo de comentário ou perfil sem dizer, ao lado, quem vai ler (turma, empresa, internet inteira).

**Consentimento**
- Caixa pré-marcada, só botão "OK", "ao continuar você aceita", sem como reabrir a escolha, uso bloqueado sem aceitar.
- Código de medição ou publicidade carregado no topo da aplicação, antes da escolha; envio pelo servidor de e-mail ou telefone embaralhado a plataforma de anúncios (é compartilhamento).
- Busque `posthog.init`, `mixpanel.init`, `amplitude.init`, `fbq(`, `gtag('config'`, `ttq.`, `clarity(` rodando antes de qualquer condição de consentimento.
- Variação de teste de versões (A/B) que tira, esconde ou adia a caixa de consentimento: quem cai nela é medido sem prova de aceite.
- Sem registro de prova (art. 8º, § 2º); autorização genérica (§ 4º).
- Cópia (exportação, medição, tabela derivada, suporte, provedor de IA) sem finalidade, consentimento e prazo junto; quem envia confere o valor de agora, não o da cópia.
- Lista comprada ou importada; inscrição em divulgação sem caixa própria ou sem cancelamento.

**Vazamento por tabela**
- Registro do corpo do pedido, do usuário inteiro, do aviso recebido de terceiro, de endereço com código de acesso; serviço de erros com envio de dado pessoal ligado; texto do usuário com quebra de linha forjando registros.
- Mensagem de erro que carrega valores da consulta; processos em fila que registram a carga completa. Costuma cruzar arquivos: o objeto é montado num lugar e registrado noutro.
- E-mail ou CPF como identificador na medição; dado em nome de evento, título de tela ou endereço.
- Em `track`, `capture`, `logEvent`, `identify`, `people.set`, `setUserProperties`: objeto inteiro, ou propriedades `token`, `apiKey`, `authorization`, `session`, `password`, `secret`. Cada evento manda só campos de lista fechada.
- Ferramenta de medição guardando o endereço IP inteiro e o prazo de guarda de fábrica: ligue o corte ou descarte do IP e escolha o prazo.
- Gravação de tela com texto visível, captura de corpo e cabeçalho de rede, imagens com texto; configuração remota do painel que sobrepõe o código.
- Envio de registros por `http://` ou syslog por UDP em rede pública; busque `http://` junto de `logs`, `loki`, `elastic`, `logstash`, `syslog`.
- Depurador em aplicativo ou programa que grava dado em arquivo legível por outros programas.

**Guarda e acesso interno**
- Saúde, documento, dado bancário e token de terceiro gravados em texto puro no banco; ou cifrados com chave lida do ambiente: `createCipheriv(… process.env …)`, `Fernet(os.environ…)`, `ENCRYPTION_KEY` (médio).
- Cifra em envelope: chave de dado cifrada por chave mestra que não sai do serviço de chaves; uma mestra por tipo de dado e ambiente, rodízio ligado.
- Versão da chave gravada junto do dado, para ler o antigo depois do rodízio; chave nunca guardada no mesmo lugar que a cópia do banco.
- Como cifrar (modo, número único, dado associado, recusa sem chave) está no fundo `segredos-e-chaves`, "Regras de uso da cifra"; aqui fica o que cifrar e onde mora a chave.
- Painel da equipe que recebe CPF, telefone, e-mail ou endereço inteiros do servidor; "revelar" deve abrir um campo e registrar quem, qual e quando.
- Busca em base sensível sem registro de quem buscou, quando e em qual base; o termo buscado fica protegido no próprio registro.
- Balde de arquivos sem marca da classe do dado e sem varredura periódica de dado pessoal onde não devia haver.

**Direitos (art. 18)**
- Faltam rotas ou canal para confirmar, acessar, corrigir, anonimizar, bloquear, apagar, portar, saber com quem foi compartilhado e revogar; revisão de decisão automatizada (art. 20).
- Acesso: resposta simplificada imediata ou declaração completa em até 15 dias (art. 19), sem custo.
- Pedido do titular sem registro: identificador interno, tipo, entrada, como a identidade foi conferida, o que foi feito, resposta; aviso antes de vencer o prazo; o registro sobrevive à exclusão.
- Exportação em foto de tela ou PDF: tem de sair em JSON ou CSV, com tudo da pessoa, inclusive os arquivos que ela enviou.
- Verificação de identidade fraca (entrega dado a outro) ou excessiva (pede mais do que já tem).
- Exclusão que esquece tabelas filhas, arquivos, índice de busca, base vetorial (guarda de textos como números), filas, fornecedores, réplica e cópia analítica.
- Exclusão de conta sem oferecer a exportação antes, e sem prazo de arrependimento (ex.: 30 dias, conta bloqueada) antes de apagar de vez.

**Prazo, cópias e terceiros**
- Tabela com dado pessoal sem prazo nem rotina (arts. 15 e 16).
- Cópia analítica com a camada bruta aberta a todos, relatório público por link, exportação sem auditoria, devolução de dado a sistemas de relacionamento sem controle, credencial de produção fixa no fluxo de carga, cópia integral de produção em teste.
- Cópia analítica sem marca de classe em cada coluna (pessoal, saúde, cartão).
- Carga para relatórios com `SELECT *` ou "sincronizar todas as tabelas", ou entrando no banco principal com usuário que escreve; use réplica e usuário só de leitura.
- CPF ou e-mail trocado por resumo simples, que se desfaz por tentativa: use resumo com chave (HMAC) guardada fora da base de análise, após padronizar.
- Junto do código, reduza o detalhe do resto (CEP com 5 números, ano em vez de nascimento); enquanto a chave existir, segue dado pessoal.
- Relatório ou base publicada sem grupo mínimo, com quase-identificadores crus (CEP, nascimento, profissão), número exato ou consultas repetidas sem limite por pessoa.
- Antes de compartilhar ou publicar, meça: cada combinação de quase-identificadores cobre várias pessoas (k-anonimato), ou some ruído calculado (privacidade diferencial).
- Fornecedor no código ausente do aviso (art. 9º) ou sem contrato (art. 39; responsabilidade solidária no art. 42); transferência para fora do país sem mecanismo (art. 33), inclusive para provedor de modelo de linguagem.
- Fornecedor fora do país só com cláusulas europeias: exigem-se as cláusulas-padrão da Resolução CD/ANPD nº 19/2024, Anexo II, inteiras e sem mudança; anote a região do servidor.
- O prazo para ajustar os contratos a essas cláusulas venceu em agosto de 2025. Conferido em 2026-12-26; confira na documentação oficial.

**Governança**
- Sem encarregado ou canal publicado (art. 41; agentes de pequeno porte podem ser dispensados do encarregado, não do canal).
- Sem registro das operações (art. 37); sem relatório de impacto (art. 38) em alto risco: biometria, saúde, perfilamento, monitoramento em larga escala, inteligência artificial que decide sobre pessoas (crédito, seleção, nota, bloqueio de conta).
- Aviso de privacidade sem: dados, finalidade, base legal, cada fornecedor pelo nome, prazo, saída do país, como pedir direitos, contato, data e versões antigas guardadas.
- Sem roteiro de incidente: o art. 48 manda comunicar a ANPD (Autoridade Nacional de Proteção de Dados) e os titulares quando há risco relevante. O regulamento fixa 3 dias úteis (confirmar). Todo incidente fica registrado, mesmo sem comunicação.
- Registros de acesso: o Marco Civil da Internet (Lei 12.965/2014, art. 15) manda o provedor de aplicação empresarial guardá-los por 6 meses. Prazo de registro não pode ser zero nem infinito.

**Só se o produto usa ferramenta pronta de medição, gravação de tela ou serviço de erros** (nomes conferidos em 2026-12-26; confira na documentação oficial da versão usada)
- Google: `gtag('consent','default',…)` com `ad_storage`, `analytics_storage`, `ad_user_data` e `ad_personalization` em `denied`, antes de `config` ou `event`; `granted` só no aceite.
- No modo avançado do Google a etiqueta carrega e manda medição sem cookie; o teste "nenhuma chamada sai" só passa no modo básico.
- PostHog: `opt_out_capturing_by_default: true` e `opt_in_capturing()` no aceite; busque `cookieless_mode: 'always'`, que ignora o aceite.
- PostHog grava texto da página por padrão: `maskAllInputs: true`, `maskTextSelector: '*'`, `maskCapturedNetworkRequestFn` sem corpo; `ph-no-capture` tira o elemento.
- Mixpanel: `record_sessions_percent` nasce 0; `record_mask_all_text` e `record_mask_all_inputs` nascem ligados: não os desligue.
- Amplitude: nível de fábrica `medium` grava o texto; use `conservative` e `amp-block`; quando painel e código divergem, vale o painel.
- Clarity: troque `Balanced` por `Strict`, use `data-clarity-mask="true"`; a mudança leva até 1 hora e não vale para o já gravado.
- FullStory: ligue o modo `Private by Default`, sem ele grava tudo; `fs-exclude`, `fs-mask`; imagem não se mascara, só se exclui.
- LogRocket: `data-private`, `inputSanitizer`, `textSanitizer`; a rede se limpa à parte, porque limpar o campo não limpa o pedido de rede.
- Hotjar: a digitação nasce escondida, o texto da página nasce visível (menos números e e-mails); `data-hj-suppress` no que tiver dado pessoal; SVG dentro da página não se esconde.
- Busca do que foi liberado: `maskAllInputs: false`, `record_mask_all_*: false`, `record_unmask_*_selector`, `ph-no-mask` (celular), `fs-unmask`, `amp-unmask`/`data-amp-unmask`, `data-clarity-unmask`, `data-hj-allow`, `data-public`.
- Sentry JavaScript 10.57 ou mais nova e Python 3.0 ou mais nova: `dataCollection` / `data_collection` escrito, porque os padrões novos gravam IP, cookies, cabeçalhos e corpos.
- Nesse ajuste: `userInfo: false`, `httpBodies: []`, `cookies: false`, `databaseQueryData: false`, cabeçalhos e parâmetros com lista `deny` incluindo `cpf`, `email`, `forwarded`, `-ip`.
- Sentry antigo: `sendDefaultPii: false` (Python `send_default_pii=False`); em qualquer versão, `beforeSend` apaga corpo, cabeçalhos e cookies.
- No registro comum, lista de campos apagados (`redact`): `authorization`, `cookie`, `password`, `senha`, `token`, `cpf`, `email`, `cardNumber`; ajuste desligado não basta, filtra-se na saída.

## Como atacar com o produto ligado

Só em cópia local, com pessoas fictícias.
1. Crie duas pessoas com valores marcadores únicos em todos os campos.
2. Abra o produto sem aceitar nada e anote cada chamada de rede; repita após "recusar tudo" e após revogar, em cada versão de tela em teste.
3. Use cadastro, pagamento de teste, recuperação de senha; provoque erros. Procure os marcadores em registros, arquivos temporários, chamadas de medição e endereços.
4. Assista à gravação de tela gerada em ambiente de teste.
5. Peça exportação da pessoa A: confira completude e ausência da B. Peça com identificador da B.
6. Apague A; varra todos os depósitos e fornecedores simulados; restaure uma cópia e confira se A é apagada de novo.
7. Adiante o relógio e rode as rotinas de prazo.
8. Retire o consentimento de A e rode exportação, divulgação por e-mail e análise: A não aparece em nenhuma.
9. Leia a tabela de dado sensível direto no banco: valor cifrado; só a credencial do banco não decifra.
10. Abra o painel da equipe e leia a resposta do servidor: valor inteiro ausente; "revelar" e busca em base sensível aparecem no registro.
11. Filtre um relatório até sobrar uma pessoa, e repita somas parecidas: o relatório não responde.
12. Rode o resumo de um CPF fictício contra todos os CPFs possíveis: sem a chave, não volta.

## Alarmes falsos comuns
- Dado retido após exclusão por obrigação legal (nota fiscal, registro de acesso): correto se bloqueado, separado e com prazo.
- E-mail usado para executar o próprio contrato: não pede consentimento.
- Dado anonimizado sem caminho de volta: fora da lei. Confira se não há tabela de correspondência.
- Cópia de segurança que ainda contém o apagado: aceitável com expiração definida e reaplicação ao restaurar.
- Código de medição presente no repositório mas só iniciado após o aceite.
- Identificador interno em registro: é pessoal se religável, mas é a forma correta; não é vazamento por si.
- Conta em prazo de arrependimento ainda no banco: correto se bloqueada, fora de medição e divulgação, e apagada ao fim do prazo.
- Registro do pedido do titular guardado depois da exclusão: correto sem os dados apagados.

## Gravidade
- **Crítico:** dado pessoal em evento, registro ou relatório público; senha, CPF ou cartão capturado na gravação de tela; dado de criança sem responsável; exportação que entrega dado de outra pessoa; sessão ou chave em evento de medição.
- **Alto:** medição antes do consentimento; sem exclusão real; e-mail como identificador na medição; compartilhamento não informado; sem roteiro de incidente; dado sensível em texto puro no banco; painel da equipe com dado inteiro; relatório "anônimo" que entrega a pessoa; resumo de CPF sem chave.
- **Médio:** sem prazo de guarda; endereço IP não anonimizado; cópia analítica sem máscara com acesso restrito; aviso desatualizado; chave de cifra lida do ambiente; registros viajando sem cifra; busca em base sensível sem registro.
- **Baixo:** inventário incompleto sem exposição; texto do aviso pouco claro; exportação em formato que não se reaproveita.

