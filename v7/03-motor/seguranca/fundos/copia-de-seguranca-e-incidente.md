# Cópia de segurança e incidente — arquivo fundo de auditoria

O que vive só no painel do provedor (retenção, plano, alarmes) pede validação humana; ausência no repositório não é prova de ausência.

## O que procurar no código

**Cópia**
- Nenhuma rotina automática do banco principal; retenção zero; dependência de recurso pago que não se sabe ativo.
- Banco gerenciado: no painel do plano contratado, anotar cópia diária ativa, volta a um instante ativa (muitas vezes paga à parte) e prazo de guarda.
- Exportação sem cifra; arquivo de cópia em pasta pública, repositório ou armazenamento aberto.
- Destino na mesma conta, região ou credencial da aplicação; sem versionamento nem trava de imutabilidade, ou trava que administrador remove.
- O programa da cópia lê o banco com usuário só de leitura; credencial que grava na origem deixa o invasor da cópia apagar a produção.
- Réplica, cópia e pacote de suporte são lidos por no máximo quem lê o dado principal, e a chave que os cifra não é mais compartilhada.
- Cliente que exigiu país ou região: cópia, reserva, cache, registro, medição e exportação de suporte ficam lá; região fora do ar falha, não desvia.
- Chave de cifra da cópia guardada só no ambiente que pode cair.
- Recuperação dos segredos escrita e ensaiada para quando o cofre ou a conta dele cai: cópia cifrada, chaves divididas entre pessoas, uso registrado, troca depois.
- Cobre o banco e esquece arquivos, segredos, configuração e índice que não se reconstrói.
- Falha silenciosa: roteiro que ignora erro no meio de uma cadeia de comandos e envia arquivo vazio; sem alerta de ausência de execução.
- Nenhum registro de restauração. Este é o ponto central.
- Teste da volta sem rotina: todo mês, trabalho agendado baixa a última cópia, decifra, repõe em banco descartável e confere contagem e registro recente.
- Ensaio de volta com mais de 90 dias não vale (regra da casa); ele inclui recriar do zero o depósito de arquivos e o índice de busca, com duração medida.
- Programa local: migração do banco sem cópia prévia; atualização que sobrescreve dados do usuário.
- Retenção infinita de dado pessoal; restauração que ressuscita quem pediu exclusão.

**Só se o produto guarda cópia em armazenamento de objetos da AWS** (conferido em 26/12/2026; confira na documentação oficial)
- Trava do S3 em Object Lock modo `COMPLIANCE`; no modo `GOVERNANCE`, quem tem `s3:BypassGovernanceRetention` apaga. A trava protege a versão, não impede o marcador de apagado.
- AWS Backup: trava do cofre com `ChangeableForDays` (mínimo 3) cria modo Compliance; passado esse prazo, ninguém tira, nem a AWS; sem o campo fica Governance.
- Cuidados da trava: retenção "Always" em cofre trancado guarda para sempre e custa; fechar a conta apaga o cofre depois de 90 dias.
- Sem trava Compliance, ligar `MFA Delete` no balde de cópias, para que chave de acesso vazada não baste para apagar versões (não conferido; confira na documentação oficial).
- Réplica automática entre regiões com versões ligadas e replicação das marcas de exclusão desligada, ou o apagamento se repete na réplica (não conferido; confira na documentação oficial).

**Só se o produto usa PostgreSQL em servidor próprio** (conferido em 26/12/2026; confira na documentação oficial)
- Volta a um instante exige `wal_level` `replica`, `archive_mode=on` e `archive_command` com cópia física de base; `pg_dump` não serve para isso.

**Mudança de estrutura**
- Coluna obrigatória acrescentada direto em tabela grande; restrição ou chave estrangeira validada de uma vez; mudança de tipo que reescreve a tabela; índice criado bloqueando escrita.
- Remover ou renomear no mesmo envio em que o código deixa de usar: cruze a migração com todo o código, inclusive tarefas em fila, relatórios e versões antigas do aplicativo ainda instaladas.
- Atualização da tabela inteira numa só transação; preenchimento não repetível.
- Preenchimento em lotes de mil a dez mil linhas, com pausa entre eles, olhando o atraso da réplica.
- Troca da leitura sem contar antes: só com zero linhas de campo novo vazio e antigo preenchido, mantendo a leitura antiga como reserva.
- Coluna antiga removida antes de parar a escrita dupla e esperar de 7 a 14 dias, que é o caminho de volta (regra da casa).
- Sem tempo limite de bloqueio; migração na partida de cada instância; sincronização automática de estrutura em produção; comando manual; migração já aplicada e depois editada.
- Valores de partida no começo da migração: `SET lock_timeout = '3s'; SET statement_timeout = '15min';`; estourou, tentar outra hora, nunca aumentar.
- Um banco ou esquema por cliente: lista de quem migrou e de quem falhou, conferida cliente por cliente.

**Só se o produto usa PostgreSQL** (conferido em 26/12/2026; confira na documentação oficial)
- Campo obrigatório: `ADD CONSTRAINT x CHECK (campo IS NOT NULL) NOT VALID`, depois `VALIDATE CONSTRAINT x`, depois `SET NOT NULL` (versão 12 em diante).
- Chave estrangeira em duas etapas: `ADD CONSTRAINT ... FOREIGN KEY ... NOT VALID` e, em outro passo, `VALIDATE CONSTRAINT`.
- Índice com `CREATE INDEX CONCURRENTLY`, fora de transação; se falhar fica índice inválido que pesa na escrita: `DROP INDEX` e repetir, ou `REINDEX INDEX CONCURRENTLY`.

**Só se o produto usa MySQL** (conferido em 26/12/2026 na versão 8.4; confira na documentação oficial)
- Pedir `ALGORITHM=INPLACE, LOCK=NONE` faz o comando falhar em vez de travar em silêncio; sem suporte, usar ferramenta de mudança online; índice `FULLTEXT` e `SPATIAL` bloqueiam escrita.

**Monitoramento**
- Só impressão solta de texto; sem coletor de erros; sem identificador de pedido entre serviços.
- Identificador repassado em chamadas e filas pelo cabeçalho padrão `traceparent`, para juntar a história de vários serviços.
- Registro sem limite de tamanho e quantidade (em contêiner, `max-size` e `max-file`; em servidor, rotação): o disco enche e o atacante provoca isso repetindo erros.
- Registro sem hora em UTC com fuso escrito: num incidente, os horários de dois serviços não batem.
- Erro gravado como texto único, sem tipo, mensagem, código e pilha em campos separados para agrupar, contar e filtrar dado pessoal.
- Alarme de causa (processador) sem alarme de sintoma (erro, demora); jornadas críticas sem verificação periódica; métrica rotulada por usuário ou e-mail; alerta para canal sem leitor; sem roteiro anexo.
- Faltam medidas mínimas: por serviço crítico, quantidade de pedidos, erros e demora; por recurso, uso, fila e erros.
- Sem meta de funcionamento escrita (ex.: 99,9% dos pedidos abaixo de 300 ms em 30 dias), margem gasta acompanhada e alarme de demora alta por 10 minutos.
- Publicação, troca de chave e mudança de configuração não marcadas na linha do tempo das medidas.
- Registro de segurança sem alerta: ação de administrador, troca de papel e rajada de recusas de acesso ou de login não avisam ninguém.
- Sem alarme quando bloqueios do filtro ou falhas de processamento de arquivos sobem de repente: sinal de ataque em curso.
- Idade da última cópia boa não vigiada contra o RPO, nem o tempo de queda contra o RTO; pega o caso em que nada falha, mas nada roda.

**Incidente e desastre**
- Sem roteiro, sem níveis de gravidade com critério e tempo de resposta, sem responsável e substituto, sem plano de aviso a clientes.
- Tabela de gravidade da casa: 1, fora do ar ou perda para todos, confirmar em 15 minutos e avisar em 30; 2, função crítica ruim, 30 e 30; 3, função secundária com contorno, 1 dia útil; 4, aparência, vai para a lista.
- Aviso que não acorda ninguém: ferramenta de plantão insiste até alguém confirmar e passa ao substituto; e-mail ou canal sozinho não conta; dono sozinho, aviso no telefone.
- Incidente grave sem uma pessoa no comando, outra mexendo no sistema e outra avisando, tudo num canal próprio que vira a linha do tempo.
- Sem página de estado hospedada fora do produto, que muda por verificação automática ou como primeira tarefa de quem avisa, e e-mail aos clientes em 30 minutos (regra da casa).
- Sem endereço para receber aviso de falha: `/.well-known/security.txt` por HTTPS com `Contact` e `Expires` a menos de um ano (RFC 9116, conferido em 26/12/2026; confira na documentação oficial).
- Sem lista de segredos e de como trocar cada um; segredo que exige nova versão do aplicativo para ser trocado; sem como encerrar sessões.
- Número de mensagens tomado: roteiro escrito para revogar o token, desligar aparelhos ligados, trocar a chave, parar envios e avisar clientes por outro canal.
- Sem registro de auditoria imutável para reconstituir o que houve. Sem registro do tráfego de rede (flow logs) com prazo de guarda, não se sabe depois quem falou com quem; ver fundo publicacao-e-infraestrutura, Rede.
- Dado pessoal: sem passo para comunicar a autoridade nacional de proteção de dados e os titulares (o regulamento fixa 3 dias úteis; confirmar na fonte oficial).
- Comunicação à autoridade e aos titulares em 3 dias úteis, preliminar só com justificativa, completada em 20 dias úteis (Resolução CD/ANPD 15/2024; conferido em 26/12/2026; confira na documentação oficial).
- Sem tempo de parada (RTO) e perda aceitável (RPO) definidos; fornecedores críticos sem plano de queda; troca para reserva nunca exercitada; análise pós-incidente que aponta culpados ou ações sem dono.
- Análise escrita obrigatória do incidente grave, sem culpados, em até 5 dias úteis (regra da casa): impacto, linha do tempo, causas, o que funcionou, ações com dono e prazo.

**Continuidade**
- Estratégia de volta escolhida pelos números: repor a cópia (horas a dias); base mínima ligada (minutos a horas); reserva reduzida rodando (minutos); dois lugares ativos (segundos).
- Tempo parado aceito menor que repor a cópia: réplica viva do banco e dos arquivos em outra região; ela não substitui a cópia, porque repete o apagamento.
- Com mais de uma região ou origem: verificação de saúde ligada à troca de endereço ou ao balanceador, testada; sem isso, usuários seguem indo ao lugar que caiu.
- Troca para a reserva exercitada e registrada a cada 90 dias no máximo (regra da casa), quando existe reserva.

## Como atacar com o produto ligado

Só em cópia local ou ambiente descartável, com dados falsos.
1. Grave marcadores, gere a cópia, destrua o banco de teste, restaure num ambiente vazio seguindo só o roteiro. Compare e cronometre.
2. Entregue cópia corrompida, incompleta e vazia: a conferência precisa reprovar.
3. Com a credencial da aplicação, tente apagar e sobrescrever cópias.
4. Aplique a migração com volume realista e escrita contínua; meça bloqueios; interrompa no meio; volte a versão do código.
5. Simule o fornecedor fora e o banco indisponível: confira aviso e comportamento.
6. Ensaie invasão: chave falsa vazada; cronometre conter, trocar, encerrar sessões e avisar.
7. Com a credencial do programa da cópia, tente escrever e apagar no banco de origem: precisa falhar.
8. A cada três meses, fora da produção, desligue uma dependência ou deixe-a lenta: o aviso toca, a página de estado muda e o roteiro resolve.
9. Faça uma conta de teste virar administrador e erre o login em rajada: o alerta chega a quem lê.

## Alarmes falsos comuns
- Uma só região, com cópia testada fora dela ou risco aceito e prazo que permite: não é falha.
- Produto pequeno em uma região com volta testada está certo; reserva viva e troca automática só quando os números exigem.
- Sem plantão formal em projeto pessoal.
- Índice bloqueante ou coluna obrigatória em tabela nova ou minúscula.
- Dado descartável ou recriável sem cópia.
- Volta de estrutura por nova migração para a frente, desde que ensaiada.
- Cópia gerenciada pelo provedor sem roteiro no repositório: validar, não acusar.

## Gravidade
- **Crítico:** sem cópia automática; volta nunca testada; cópia exposta publicamente; cópias que caem junto com a produção; mudança que bloqueia ou perde dados de tabela grande em produção.
- **Alto:** cópia sem cifra ou apagável; sem recuperação por instante em banco crítico; remoção ou troca de nome sem fases; sem coletor de erros nem roteiro de incidente; ação privilegiada sem alerta.
- **Médio:** falha de cópia sem aviso; sem tempo limite de bloqueio; sem níveis de gravidade; tempos de recuperação não definidos; cofre como ponto único sem recuperação ensaiada; registro sem limite de tamanho.
- **Baixo:** sem ensaios periódicos, painéis não versionados, métricas de resposta não acompanhadas.
