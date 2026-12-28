# Aplicativo e programa local — arquivo fundo de auditoria

Atacantes a considerar: outro aplicativo, outro usuário do sistema, processo filho confinado, documento não confiável, conteúdo web remoto. Dano do usuário contra si mesmo, na mesma conta, não é violação. Lista de referência pública: MASVS, da OWASP.

## O que procurar no código

**Endereços e telas embutidas.** Rota de link próprio que altera dado, faz pagamento ou conclui login; retorno de login sem vínculo com aplicativo, conta, operação e validade; conferência de domínio por "contém" ou "termina com"; segunda instância que repassa argumentos sem autenticar. Ponte nativa exposta a qualquer página; origem conferida só no carregamento inicial, não após redirecionamento ou em quadro interno; acesso universal a arquivos; integração com o sistema ligada.
- Arquivo arrastado, colado, compartilhado, aberto por associação ou por ação de notificação é hostil: antes da operação privilegiada, confira tipo real, intenção atual e destino.
- No computador, a instância principal autoriza a rota final do endereço próprio, e o registro do endereço no sistema fica protegido contra gravação por outro programa.
- Confirmação (notificação, atalho, miniaplicativo, biometria) vale só para a ação, o recurso, a conta e o prazo exibidos; vencida ou de outro perfil, não executa.
- Biometria: a chave liberada é invalidada quando o cadastro biométrico muda; aceitar a senha do aparelho como alternativa é decisão escrita; conta e ação conferidas de novo antes de gravar.

**Comunicação entre processos.** Soquete, canal nomeado, porta local, componente exportado, intenção pendente mutável ou implícita. Sinal: o identificador do chamador ou do recurso vem da própria mensagem. Autorize a operação e o recurso final depois de interpretar o pedido. Porta local sem conferência de `Host` é alcançável por página web.
- Descritores não herdados sem querer pelo processo filho; soquete, trava, porta e memória compartilhada criados com permissão fechada, apagados no fim e no reinício; canal velho recusado.
- Soquete e arquivo de dispositivo com modo, dono e grupo definidos na criação; comandos de depuração e de compatibilidade passam pela mesma autorização do principal.
- Aparelho achado por anúncio na rede local (mDNS, Bonjour) não está provado: anúncio sem identificador nem segredo, autenticação dos dois lados e autorização por operação.

**Privilégio elevado.** Auxiliar ou instalador que aceita caminho, comando ou manifesto gravável pelo usuário depois da autorização; segue atalhos; confere e reabre. Componente com privilégio elevado faz o mínimo e revalida tudo.
- Privilégio conferido no espaço de nomes dono do objeto, não no de quem chama, e depois a posse do objeto; abrir com sucesso não é autorização.

**Armazenamento.** Token em preferências, arquivo ou registro; gravação segura que cai para texto puro; item do cofre amplo, sincronizado ou sem conta; cópia de segurança que leva token; dados que sobrevivem à saída; permissão de arquivo aberta.
- Item do cofre legível só com o aparelho desbloqueado e marcado como só deste aparelho quando a credencial pertence a ele.
- Estado restaurado de cópia exige novo login e novo vínculo com conta, aparelho e instalação: é regra do produto, o sistema não faz sozinho.

**Comandos, arquivos e atualização.** Concatenação para o interpretador; argumento começando com `-`; endereço passado sem aspas ou sem o marcador de fim de opções (`--`), ou, se o programa não o aceita, sem recusar valor que comece como opção (no Windows, também com `/`); extração de pacote compactado com `../`; arquivo temporário com nome previsível; atualização sem assinatura, com assinatura conferida em outro arquivo, ou que aceita voltar para versão antiga vulnerável; busca de biblioteca ou plugin em pasta gravável por quem tem menos confiança (sequestro de carregamento).
- O atualizador confere produto, versão, plataforma, canal, destino e prazo; dados e arquivo vêm da mesma liberação; instalação inteira ou nenhuma, com recuperação.
- Quem pode assinar está escrito (esteira, repositório, ramo, ambiente, papel da chave, quantas assinaturas); quem recebe confere isso, não só a assinatura válida; chave trocada, vencida ou cancelada barra na dúvida.
- Extensão desligada, atualizada, voltada de versão, removida ou com permissão mudada perde permissões, ganchos e credenciais antigas; versão antiga ou cancelada é recusada; permissão nova pede novo "sim"; cada chamada confere a permissão atual.

**Memória (linguagens sem proteção e trechos inseguros).**
- Tamanho: refaça a conta pelo pior caso. `a - b` com `b > a`, `quantidade × tamanho` que estoura, corte de 64 para 32 bits, `-1` como sinal virando número enorme, bytes confundidos com elementos.
- Mesma unidade e mesma profundidade de ponteiro na leitura, conferência, alocação, chamada e cópia; conferir com a unidade errada da alocação continua errado.
- Leitor de binário confere posição, contagem de seções, símbolos e sobreposição de faixas, cada um como conferência própria.
- Dado não inicializado que sai para outro processo ou usuário.
- Uso depois de liberar e liberação dupla nos caminhos de erro, cancelamento e fechamento.
- Depois de transferir a posse, anule ou marque o ponteiro; libere com o alocador do mesmo ambiente, no ponteiro original.
- Confusão de tipo; corrida entre fluxos.
- Função presa a um fluxo (de tela, de evento) só chamada nele; prove que retorno tardio não chega depois do encerramento.
- Antes de descarregar módulo ou plugin, encerre fluxos, retornos e vistas de dados dele; revise também a limpeza de carga que falhou.
- Fronteira entre linguagens (FFI): posse, comprimento, disposição e alinhamento divergentes; exceção atravessando a fronteira.
- Na chamada estrangeira com argumentos variáveis, converta cada um para o tipo lido; confira disposição ou versão da biblioteca realmente ligada.
- Formato de impressão vindo de fora.
- No núcleo do sistema: ler duas vezes a mesma memória do usuário; aceitar indicadores desconhecidos e campos reservados.

**Saída de arquivos.** Exportação, empacotamento, cópia de segurança ou envio que percorre uma pasta e aceita o item por um teste que segue atalho (`is_file`, `exists`, abrir pelo nome): um atalho posto na pasta leva para dentro do pacote um arquivo de fora. O controle confere sem seguir (`lstat`) e só aceita arquivo comum de dentro da pasta.
- Arquivo recebido de outro aplicativo por endereço de conteúdo: abra com a permissão de quem enviou, recuse destino na pasta privada, confira pelo descritor e largue a permissão.

**Planilha exportada.** Texto de outra pessoa gravado sem tratamento vira fórmula ao abrir. Procure exceções à proteção para o que parece inofensivo: cada uma é uma passagem. A regra completa está em `entradas-hostis`.

**Dado mandado ao serviço.** Liste cada envio e a função que o pede. Falha: histórico, nome de arquivo aberto, texto digitado ou conteúdo inteiro enviado a cada mudança, "para o caso de precisar", quando um dado menor ou uma conta feita no aparelho bastaria.

**Fixação de certificado**, quando existe: vale em todas as bibliotecas de rede do programa e recusa a conexão quando falha.
- Não aceita autoridade instalada pelo usuário nem de depuração, e cobre redirecionamento, tela embutida, sessão em segundo plano e bibliotecas de terceiros.

**Rede do pacote.** Leia a configuração de rede declarada (no iOS, `NSAppTransportSecurity`; no Android, a configuração de segurança de rede e `usesCleartextTraffic`): exceção geral que libera tráfego sem cifra é falha, mesmo que o código só use endereços seguros hoje.

Entre arquivos: compare o que um lado garante (validado, único, decodificado) com o que o outro presume.

**Só se o produto é aplicativo de celular com link de domínio (conferido em 2026-12-26; confira na documentação oficial).**
- Android, `assetlinks.json` com `package_name` e `sha256_cert_fingerprints` do certificado que assina a versão publicada; iOS, `apple-app-site-association` com `appIDs` = `TeamID.bundleID` exatos e `components` estreitos.
- Os dois arquivos por HTTPS, sem redirecionamento, um por domínio ou subdomínio; filtro não verificado nunca recebe código de login; endereços e rotas de teste fora da versão final.

**Só se o produto usa Electron (conferido em 2026-12-26; confira na documentação oficial).**
- Janela com conteúdo remoto: `contextIsolation`, `sandbox` ligados e `nodeIntegration` desligado já são padrão; procure quem os desliga (`nodeIntegration: true`, `contextIsolation: false`, `sandbox: false`).
- A carga prévia (preload) expõe funções estreitas, com argumento e remetente (`sender`) conferidos; nunca o `ipcRenderer` bruto nem módulos do sistema.

**Só se o produto é aplicativo Android (conferido em 2026-12-26; confira na documentação oficial).**
- Componente exportado não abre com a própria identidade um `Intent` vindo nos extras; confira o destino (`resolveActivity`) ou use `IntentSanitizer`.
- `PendingIntent` com `FLAG_IMMUTABLE` e ação, componente e pacote definidos; todo componente declara `android:exported`, padrão `false`; procure `removeLaunchSecurityProtection()`, que desliga a proteção nova contra repasse.
- `dataExtractionRules` com `<cloud-backup>` e `<device-transfer>` excluindo tokens e a marca de aparelho; `allowBackup="false"` sozinho não basta, alguns aparelhos ainda transferem.
- Notificação com texto mínimo; na tela bloqueada, `VISIBILITY_PRIVATE` ou `VISIBILITY_SECRET` com `setPublicVersion()`; para não ir ao relógio (Wear OS), `setLocalOnly(true)`; tela sensível com `FLAG_SECURE` (bloqueia o print e telas não seguras) e, a partir do Android 13, `setRecentsScreenshotEnabled(false)` (tira a imagem da lista de apps recentes) (conferido em 26/12/2026; confira na documentação oficial).
- Cópia sensível marcada com `EXTRA_IS_SENSITIVE`, limpa com `clearPrimaryClip()` antes do Android 13; `FLAG_SECURE` não protege contra sobreposição (`HIDE_OVERLAY_WINDOWS`).

**Só se o produto roda no Windows (conferido em 2026-12-26; confira na documentação oficial).**
- Programa chamado só pelo nome é procurado na pasta atual antes do `PATH`; pelo `cmd.exe`, ela vem primeiro. Chame pelo caminho completo, entre aspas.

**Só se o produto roda no núcleo do sistema ou controla dispositivo.**
- Cada caminho de despacho, compatibilidade e liberação comparado lado a lado, com um só conferente; índice da tabela de operações conferido; tamanho declarado abaixo do mínimo recusado.
- Dispositivo com acesso direto à memória: janela negada por padrão antes de ligar e após reinício; endereço, tamanho e contagem conferidos sem corte contra a região alocada, na cópia que ninguém altera.

**Só se o produto gera código em execução ou hospeda módulos.**
- Compilador em execução: rode a mesma entrada no caminho otimizado e no simples, comparando tipos, limites e efeitos.
- Módulo WebAssembly hospedado: funções oferecidas por lista explícita, pastas abertas mínimas, posição e tamanho do convidado conferidos sem estouro, identificadores conferidos contra a instância.

**Só se o produto assina transações (carteira).**
- A tela de aprovação sai dos mesmos bytes assinados e mostra rede, destino, quem pode gastar, valor e cada chamada interna; dado que não decodifica é recusado.
- Simulação mostrada vale só para o estado atual.

**Só se o produto é um aparelho (firmware, rádio, equipamento).**
- Porta de depuração (JTAG, UART, SWD) e comando de fábrica fechados na versão final, ou com autorização por aparelho e operação; nenhum modo de partida volta ao estado de fábrica.
- Decisão de segurança resistente a falha provocada: resultado padrão é falha, valor de aprovação não trivial, conferência repetida antes de mudar de estado, nenhum desvio depende de segredo.
- Botão de presença e trava física vêm de sinal que programa e rede não escrevem, valem para uma ação e, perdidos ou velhos, levam ao estado seguro.
- Partida segura: cada etapa, inclusive recuperação, conferida com chave não revogada, versão mínima em memória protegida e medida sobre os bytes executados; erro para a partida.
- Atualização de firmware: manifesto autenticado cobre cada parte, base da diferença, modelo e versão de segurança; conferido inteiro antes de extrair, gravar ou ativar; USB, serial e recuperação passam igual.
- Chave raiz no módulo de chaves não sai; cada comando confere chamador, tipo e estado; chave importada é autenticada e serve a um só uso.
- Quadro sem fio (Bluetooth e semelhantes): cada um confere estado, par e integridade; sem cifra depois da proteção, recusado; contador contra repetição sobrevive a reinício; pareamento com força mínima; vínculo guardado preso ao mesmo par, sem passar a outro aparelho.

## Como atacar com o produto ligado

Só em cópia local, com conta e dados de teste, sem rede externa. Pare no menor efeito observável.

1. Liste entradas: links, argumentos, variáveis, arquivos, portas, soquetes, componentes exportados.
2. Dispare cada link com parâmetros forjados, repetidos e vencidos, com e sem sessão.
3. De um programa de teste, chame o canal local pedindo operação e recurso de outra conta.
4. Forneça nomes de arquivo e argumentos com separadores, aspas, `--` e `../`; observe um efeito inofensivo, como um arquivo marcador.
5. Troque um arquivo por atalho entre a conferência e o uso, com agendamento controlado.
6. Ofereça atualização local adulterada e antiga.
7. Faça saída e troca de conta e inspecione disco, cache e notificações. Repita a saída sem rede, reconecte e tente usar a sessão antiga no servidor.
8. Extraia textos do pacote final procurando segredos. Use o programa com a rede observada e compare cada envio com a função em uso.
9. Rode o leitor de formato com entradas malformadas num arnês mínimo, com detectores de memória e limite de tempo.
10. Leia o pacote pronto, não só o código: manifesto juntado, direitos declarados, regras do instalador, registro de endereços e permissões de arquivo; biblioteca pode expor componente.
11. Diga quais trechos os detectores cobriram: montagem, código gerado, alocador próprio e biblioteca estrangeira escapam; para corrida, use agenda repetível ou detector de fluxos.

## Alarmes falsos comuns

- Identificador público embutido por desenho, sem poder além do que o usuário já tem.
- Componente exportado protegido por permissão de assinatura.
- Ler o próprio token na própria conta com o aparelho desbloqueado.
- Falta de fixação de certificado quando não é requisito: melhoria, não falha.
- Queda só alcançável por entrada do próprio operador.
- Trecho marcado como inseguro, mas com tamanho conferido em linha citável.
- Não declare execução de código quando só observou queda.
- Manifesto, assinatura e convenção binária não vistos no repositório: "validação humana".

## Gravidade

- **Crítico:** conteúdo remoto ou documento executa código; atualização aceita pacote sem assinatura; segredo de serviço embutido que dá acesso a todos os dados.
- **Alto:** outro aplicativo toma a conta ou aciona operação protegida; usuário comum ganha privilégio; o que a pessoa visita, abre ou digita sai sem necessidade; corrupção de memória alcançável por entrada remota.
- **Médio:** vazamento local de dado sensível com precondição; queda remota de serviço compartilhado de alcance limitado.
- **Baixo:** endurecimento, como captura de tela permitida em tela pouco sensível.
