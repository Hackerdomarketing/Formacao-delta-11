# CHANGELOG — Formação Δ-11

# Delta-11 v7.1.23 (2026-12-28) — menos alarme falso de senha, aviso em vez de bloqueio

### O que mudou na conferência de senhas

- A esteira só recusa o que tem certeza de ser segredo: um valor igual ao do cofre ou do `.env` do produto, ou uma chave no formato conhecido de um fornecedor (Stripe, GitHub, AWS, OpenAI e outros). Nomes de variável como `AUTH_TOKEN_STORAGE_KEY`, textos de tela sobre senha e endereços montados com variáveis passam a entrar sem recusa.
- O que só parece senha (um valor escrito numa variável chamada `password`, uma senha dentro de um endereço, a pasta pessoal num comentário) gera um aviso, com o arquivo e a linha, sem mostrar o valor. O ATLAS pergunta se você quer mudar, tirar ou manter. Um aviso sem resposta nunca impede a entrega; ele fica listado na versão final.
- As chaves que são públicas por desenho passam sem aviso: a chave do manifesto de uma extensão do Chrome, as chaves `pk_` do Stripe e do Clerk, a chave anônima do Supabase, o identificador de login OAuth e outras. A chave do Firebase e do Google Maps (`AIza…`) tem o mesmo formato da chave secreta do Gemini: ela avisa uma vez e, depois que você confirma que é pública, passa a entrar sem aviso.
- Passam a ser recusadas quatro chaves secretas que antes escapavam: a `sk.` do Mapbox, a `phx_` do PostHog, a `os_v2_app_` do OneSignal e a chave privada VAPID das notificações.

### Repositório público

- Antes de cada envio ao GitHub, a esteira confere se o repositório ficou público. Se ficou, ela não envia; o ATLAS explica e oferece voltar a privado ou publicar uma cópia limpa, sem as anotações internas do time (`.delta-11/`, `.claude/`, `CLAUDE.md` e as outras).

### Iscas (opcional)

- Se você pedir, o SHIELD pode pôr no servidor do produto uma senha falsa que avisa quando alguém tenta usá-la. Ela é registrada numa lista de liberação, fora do cofre e fora do GitHub, guardando só a impressão digital do valor. Uma senha que está no cofre ou no `.env` nunca pode ser registrada como isca.

## Delta-11 v7.1.22 (2026-12-28) — quadro de tarefas e testes em outra máquina

### Acompanhe as entregas pelo painel

- Use **Abrir o quadro** para ver as tarefas da camada em andamento. Na Camada 5, se houver equipes, escolha uma delas ou acompanhe todas juntas.
- Abra um cartão para ver quem participou, ler as instruções completas no mesmo campo e acompanhar o histórico. O quadro é somente para consulta. Uma tarefa devolvida para ajustes acompanha o responsável atual.
- A página funciona com arquivos locais. Use **Voltar ao painel** para retornar à visão geral.

### Escolha onde testar

- Os testes da entrega continuam no seu computador por padrão. Se preferir, peça ao ATLAS para configurar uma máquina isolada por SSH ou um repositório privado exclusivo para testes pelo GitHub Actions. Também é possível usar uma máquina Ubuntu do Ubicloud pelo GitHub Actions.
- O ATLAS orienta o cadastro das credenciais no cofre do produto, confere o destino e pede sua autorização antes de cada tentativa que possa gerar cobrança. O Ubicloud exige a ligação do aplicativo ao repositório.
- A esteira verifica se a resposta corresponde ao código enviado. Uma interrupção ou uma resposta de outra rodada impede a aprovação. Você pode pedir ao ATLAS para voltar aos testes locais.

## Delta-11 v7.1.21 (2026-12-28) — um CRONOS para todas as equipes da camada

### Como fica o trabalho

- Na Camada 5, um único CRONOS acompanha as equipes que constroem funcionalidades em paralelo. Cada equipe continua com seu quadro. Se duas equipes tiverem uma tarefa chamada `front-1`, o pedido, o teste e o prazo de cada uma ficam ligados ao quadro certo.
- Antes de distribuir o trabalho, o CRONOS registra o que será entregue, como conferir o resultado e quais tarefas dependem de outras. Na Camada 2, o Destruidor examina as regras do produto e o plano de tarefas separadamente.
- O CRONOS recebe avisos quando falta uma parte da ordem de trabalho ou um pedido continua sem resposta. O selo reúne os prazos, as dúvidas e as falhas registradas pelas equipes.

### Testes e publicação

- O quadro da tarefa define quais testes o agente roda. Nas Camadas 1 a 4, roda o conjunto completo. A partir da 5 e nos pedidos pequenos, roda os testes da pasta alterada. A esteira confere o conjunto completo antes de aceitar a entrega.
- A esteira diferencia as configurações de teste das usadas na publicação. A conferência de segurança acompanha o produto desde as decisões iniciais até a versão que vai ao ar.
- Na Camada 6, o time registra no laudo o que examinou, o que corrigiu e o que ainda precisa de confirmação. Na Camada 7, confere se a versão que será publicada corresponde à revisada.

### Para quem já tem um produto

Peça ao ATLAS para atualizar o Delta-11. Se a Camada 2 já foi concluída, mantenha as pastas atuais. Só as novas funcionalidades precisam de manifesto. Se a Camada 6 já foi concluída, a conferência de segurança entra antes do lançamento. Para um produto que já está no ar, ela entra na próxima reabertura da Camada 5, 6 ou 7.

## Delta-11 v7.1.20 (2026-12-23) — as bibliotecas ficam num armazém único da fábrica, as cópias têm fim certo, o instalador conta o erro, e o ATLAS atualiza o Delta-11 pela conversa

### Por que existe

- **O disco enchia.** Cada produto, cada cópia de candidata e cada rodada da esteira instalava as bibliotecas de novo (por volta de 360 MB de cada vez na base de site). Num computador com vários produtos e cópias abertas, isso passou de 20 GB.
- **O instalador parava calado.** Uma atualização parou num projeto com "o teste reprovou" e mais nada: não dizia o quê, onde, nem o que fazer. A causa era disco cheio.
- **As cópias acumulavam.** Cópias de candidata e de território ficavam abertas depois da escolha, sem dono e sem fim.
- **Atualizar exigia sair da conversa** e rodar um comando.

### O que mudou

- **O armazém único das bibliotecas:**
  - as bibliotecas dos produtos passam a morar num lugar só do computador, na fábrica: `~/.delta-11/armazem-de-bibliotecas` (no Windows, `.delta-11-armazem-de-bibliotecas`, dentro da sua pasta pessoal);
  - o programa que cuida disso é o pnpm; o instalador o põe sozinho quando o computador não tem;
  - o armazém nasce vazio: cada biblioteca entra quando um produto pede. Se você apagar algo de lá, ela é baixada de novo no pedido seguinte. Sem internet, a esteira diz qual biblioteca faltou;
  - no Mac e no Windows, o segundo produto, a cópia de candidata e a cópia da esteira instalam em segundos e gastam por volta de 25 MB em vez de 360 MB;
  - **no Linux, o armazém poupa o download, não o disco.** A caixa do produto no Linux monta a pasta do produto e o armazém como dois lugares separados, e o Linux não liga um arquivo de um no outro. Lá o pnpm copia a biblioteca do armazém para o produto: instala sem baixar de novo (até sem internet), e cada produto gasta o mesmo disco que já gastava. Não piora nada em relação à versão anterior. O mesmo vale, em qualquer sistema, para um produto que mora num disco diferente do da sua pasta pessoal (nenhum sistema liga arquivos entre discos);
  - as fichas das bibliotecas (a lista de versões de cada uma, que o pnpm consulta em toda instalação) ficam junto, dentro do armazém. Sem isso, no Linux, a instalação sem internet parava mesmo com a biblioteca inteira no armazém;
  - no Windows, quem deixa o terminal dos agentes gravar no armazém é o próprio cercado, e só na conversa que usa a pasta; nenhuma permissão é posta à mão nela. Se o cercado não aceitar a pasta, o terminal continua funcionando sem o armazém e avisa uma vez;
  - a caixa do produto abre só a pasta do armazém. A pasta das chaves continua fechada, e a caixa não aceita que um comando aponte o armazém para outro lugar;
  - a base de site instala com `pnpm install`, e o BACK acrescenta biblioteca com `pnpm add --save-exact`;
  - quando uma biblioteca precisa rodar um programa próprio ao ser instalada e o produto ainda não autorizou, a esteira diz o nome dela e o comando que autoriza pelo nome. Nunca todas de uma vez;
  - a faxina é do ATLAS (`portas-do-atlas.py disco`): tira só o que nenhum produto usa.
- **As cópias:**
  - a escolha da Camada 3 encerra a rodada inteira, e a Camada 3 só sela com zero cópia aberta e zero trabalho solto;
  - a abertura da conversa limpa sozinha as cópias paradas, também com a Camada 3 aberta, e diz o que tirou e quantas seguem abertas. Se a limpeza não termina, ela diz por quê;
  - o trabalho solto de uma cópia só é guardado no git se não tiver segredo, biblioteca baixada nem peso demais (100 MB). É tudo ou nada, e a frase diz por quê;
  - o que foi guardado tem caminho de volta: `sh esteira cronos --retomar <ramo>` (só o CRONOS, na raiz do produto);
  - a caixa do produto chamada de dentro de uma cópia é sempre a da pasta principal.
- **O instalador que conta o erro:**
  - confere o espaço em disco antes de começar (5 GB) e diz quanto falta;
  - quando um teste reprova, mostra o nome e o motivo de cada caso, sem cortar;
  - a frase diz o quê, em qual projeto, o que ficou como estava e o que fazer, e pede à IA que a mostre inteira;
  - a falha ganha um relatório em `~/.delta-11/relatorios/`, sem o seu nome nem os seus caminhos, e entra na fila de defeitos do Delta-11 do projeto;
  - a conversa seguinte avisa da atualização que não terminou;
  - o commit final não depende de gancho nem de assinatura do git.
- **O ATLAS atualiza o Delta-11:**
  - pergunte "o Delta-11 está atualizado?" ou peça "atualiza o Delta-11";
  - a abertura da conversa confere sozinha, uma vez por dia, se existe versão nova e manda o ATLAS oferecer;
  - com o seu "pode", a atualização do computador inteiro roda solta do terminal (leva de 10 a 30 minutos), e `portas-do-atlas.py atualizar --andamento` diz se terminou;
  - se ela for interrompida (o computador desligou), a conversa seguinte conta;
  - enquanto ela ainda vai passar por um projeto, a esteira daquele projeto espera e diz por quê. Nada se perde.
- **No Windows, várias conversas ao mesmo tempo:** quando duas conversas registravam uma escrita no mesmo instante, uma delas podia ficar de fora do registro que o Delta-11 guarda do produto, e a conversa seguinte avisava de uma mudança que, na verdade, tinha sido liberada. Agora uma espera a outra.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`. No Windows, no PowerShell: `python -B "$HOME\Documents\VSCODE\Formacao-delta-11\v7\03-motor\ferramentas\instalar.py" --atualizar "$HOME\projetos\meu-produto"` (como no GUIA-DO-WINDOWS).
- Abra uma conversa nova depois de atualizar. Daqui para a frente, a atualização pode ser pedida ao ATLAS na conversa.
- **Produto que já existe, feito com npm:** continua funcionando como está. A troca para o armazém é uma entrega do time (o BACK), quando você quiser.
- **Quem tem cópias antigas acumuladas:** a abertura da conversa as limpa sozinha e diz o que tirou; o que tinha trabalho fica guardado no git, num ramo, com caminho de volta.

## Delta-11 v7.1.19 (2026-12-22) — o trabalho parado na mesa tem caminho de volta, as regras do produto grande são medidas por parte, e o aval em frase sobrevive à atualização

### Por que existe

- **Issue #22.** Um produto terminou a Camada 3 com arquivos prontos na pasta principal que nunca entraram pela esteira. A causa não foi a falta de cópias por território. O trabalho aprovado ficou na mesa, e nada mostrava ao CRONOS o que faltava entregar, nem a quem pertencia.
- **Relato de um aluno do Linux.** No produto Grande, a conferência somava todas as partes das regras do produto e comparava o total com 4 páginas. O modelo do tamanho diz que, no Grande, vale até 3 páginas por parte do desenho. No Médio, a conferência aceitava 4 páginas quando o modelo pede 3.
- **O mesmo relato** dizia que a caixa do produto no Linux perdia o código de saída. Isso não acontece em nenhuma versão publicada. Mesmo assim, faltava o teste que provasse isso.
- **Issue #23.** A atualização reescrevia como lista de palavras um aval do SHIELD escrito em frase.

### O que mudou

- **O trabalho parado na mesa (#22):**
  - o CRONOS roda `sh esteira cronos --na-mesa`;
  - o comando mostra, sem entregar nada, os arquivos mudados na pasta principal que não entraram pela esteira;
  - ele os separa por dono (o território em `enderecos.txt`) e mostra o comando de entrega de cada um, já com o `Entrego junto:` quando é preciso;
  - deixa à parte o que uma reabertura ainda aberta guardou (volta quando ela selar) e o que mudou no próprio motor (a atualização o troca);
  - a trava só deixa o CRONOS rodar o comando, exatamente assim e na raiz do produto;
  - no Codex, o comando é a ferramenta `esteira`, com `["cronos", "--na-mesa"]`;
  - ao abrir a conversa, se houver arquivos parados e nenhum CRONOS trabalhando, o aviso de abertura diz quantos são e manda o CRONOS rodar o comando antes de qualquer brief novo.
- **As regras do produto pelo tamanho:**
  - no Grande, cada parte de `.delta-11/regras/` é conferida contra `brief_max`, e a parte acima do limite aparece pelo nome;
  - no Médio, a soma é conferida contra `brief_max`;
  - no Pequeno e sem tamanho na abertura, nada muda.
- **A caixa do produto:** um teste novo prova, no Mac e no Linux, que o código de saída de um comando atravessa a caixa (0, 1 e 3), com e sem segredo no produto.
- **O aval em frase (#23):** a atualização mantém a frase do aval como foi escrita.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`. No Windows, no PowerShell: `python -B "$HOME\Documents\VSCODE\Formacao-delta-11\v7\03-motor\ferramentas\instalar.py" --atualizar "$HOME\projetos\meu-produto"` (como no GUIA-DO-WINDOWS).
- Abra uma conversa nova depois de atualizar.
- Num produto com arquivos mudados que não entraram pela esteira, o aviso de abertura conta quantos são, e o CRONOS mostra a lista com `sh esteira cronos --na-mesa`.
- **Quem consertou o motor à mão** (por exemplo, com cópias `.antes-do-conserto`): rode o `instalar.sh` oficial. Ele devolve o motor da versão publicada, já com a correção.

## Delta-11 v7.1.18 (2026-12-19) — as 14 issues corrigidas, o pedido pequeno não espera a camada, os segredos conferidos antes do GitHub, e o Delta-11 aprende com o que se repete

### Por que existe

- Os alunos abriram 14 issues (#7 a #20). Cada uma foi conferida no código, e as 14 eram verdadeiras.
- Em telas menores ou com zoom, a torre do painel encolhia demais. Num notebook de 1119 px, ela ficava em 41% do tamanho.
- Um pedido pequeno do dono esperava a camada inteira acabar, mesmo quando não tinha nada a ver com ela.
- Uma pesquisa no trabalho do CRONOS achou 31 pontos: regras que faltavam, recusas da trava que não diziam o caminho certo e casos que a esteira deixava passar.
- O Delta-11 conferia segredos só pelos formatos da esteira. O registro, a saída do produto e o `.env.<nome>` ficavam fora.
- As mesmas recusas se repetiam de uma camada para a outra, e ninguém juntava o que elas ensinavam.

### O que mudou

- **As issues #7 a #20:**
  - no Windows, os papéis rodam a conferência por programa (#7);
  - o `Get-Date` é aceito como comando que só lê, e o motor informa a hora (#11 e #13);
  - o teste do cercado não reprova mais o Node no Windows 11 (#20);
  - a conferência das direções acha as páginas que estão numa subpasta (#8);
  - o CRONOS ligado para se preparar fica no quadro certo, e o ATLAS e a trava não se contradizem mais (#9 e #10);
  - a impressão digital não acusa o que a própria esteira fez (#12);
  - a Camada 2 reaberta pode chamar o FRONT (#14);
  - a consulta ao remoto tem limite de tempo (#15);
  - a reabertura separa as mudanças de camadas diferentes no mesmo arquivo (#16);
  - a conferência visual ignora as páginas de história (#17) e conta os controles criados por função (#18);
  - o painel não diz mais que o CRONOS caiu quando ele foi retomado (#19).
- **O painel:** a torre do meio é medida pelo desenho de verdade. A 1119 px, ela passa de 41% para 76% do tamanho; a 1280 px, para 94%. No celular, passa de 40% para 64%. Nada corta e não aparece rolagem para o lado.
- **A pista expressa do pedido pequeno:**
  - o pedido pequeno ganha um CRONOS novo, numa pasta própria (`.delta-11/quadro/pedido-<nome>/`), mesmo com uma camada aberta, reaberta ou pausada;
  - numa tela, o PIXEL ajusta a amostra antes de o FRONT mexer no código;
  - as vagas de `paralelo_max` somam a camada e os pedidos pequenos;
  - vale também no Codex.
- **Os 31 achados do CRONOS:**
  - o CRONOS busca numa pasta, nunca na raiz;
  - fala com os construtores pelo nome que a chamada devolveu;
  - confere pelo relógio antes de pôr outro agente no lugar;
  - escreve o quadro na língua do dono e carrega as lições;
  - a trava diz o caminho que serve quando recusa;
  - a esteira entende nomes com espaço;
  - a esteira não barra de novo uma devolução do Inspetor já corrigida;
  - a esteira pede o aval quando um teste ficaria vazio;
  - o `.\.env` do Windows conta como `.env`.

  O teto da página do CRONOS subiu para 2.100 palavras.
- **Os segredos antes do GitHub:**
  - uma procura própria do Delta-11 (`ganchos/segredos.py`) reconhece 32 formatos de chave, inclusive os novos da Vercel;
  - ela confere a entrega, o envio e o registro;
  - a saída do produto mostra `[segredo]` no lugar do valor;
  - o `.env.producao` e os outros `.env.<nome>` ficam fechados como o `.env`; o `.env.example` continua aberto a todos.
- **O Delta-11 aprende com o que se repete:**
  - no fim de cada camada, a conferência junta os motivos de recusa que apareceram duas vezes ou mais (esteira, Inspetor e Selador), no máximo 5;
  - o Documentador separa cada um em lição do produto ou defeito do Delta-11 e mantém o caderno de lições em até 600 palavras (`licoes_max`);
  - depois do selo, o ATLAS conta ao dono, em até 3 linhas, o que se repetiu e o que mudou nas lições.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`. No Windows, no PowerShell: `python -B "$HOME\Documents\VSCODE\Formacao-delta-11\v7\03-motor\ferramentas\instalar.py" --atualizar "$HOME\projetos\meu-produto"` (como no GUIA-DO-WINDOWS).
- Abra uma conversa nova depois de atualizar.
- Com uma camada em andamento, peça ao ATLAS uma mudança pequena: ela sai pela pista expressa, sem esperar a camada.
- O painel fica em `.delta-11/painel/painel.html`. Abra-o no navegador e diminua a janela: a torre continua grande.

## Delta-11 v7.1.17 (2026-12-16) — o Windows 11 de uso diário funciona do começo ao fim, e o painel ganha a tela nova que se atualiza sozinha

### Por que existe

- Num Windows 11 de uso diário, com a pasta do usuário cheia, o Delta-11 tropeçou em sete pontos:
  - a instalação parava com o erro 1314 (o Windows sem o Modo de Desenvolvedor não deixa criar atalhos de pasta);
  - faltando o pacote do cercado, saía uma mensagem em inglês, difícil de entender;
  - dentro do cercado, os agentes não conseguiam rodar o Node, o Python nem o git instalados na pasta do usuário;
  - nos projetos dentro da pasta do usuário, aparecia "acesso negado" (EPERM);
  - cada comando levava minutos para começar: o cercado varria a pasta do usuário inteira (mais de um milhão de itens) a cada proibição;
  - o git recusava o produto com "dubious ownership", porque dentro do cercado o produto é de outro dono;
  - e um furo achado na revisão: no cercado reserva (o `mxc`), a limpeza que acelerava o começo teria deixado lugares proibidos abertos.
- O painel do produto ainda era a tela antiga. A tela nova, a "Máquina", já estava aprovada.

### O que mudou

- **No Windows, a instalação dá ao cercado só a leitura que ele precisa.** As pastas dos programas na casa do usuário (Node, Python, git e o pacote do cercado) recebem ler e rodar. As pastas do caminho até elas e até o produto recebem só os atributos, sem herança. A pasta do usuário inteira nunca recebe nada, nem um lugar proibido, nem a pasta que guarda um.
- **O começo é rápido numa casa cheia.** Sai da lista de proibidos o que o próprio Windows já fecha para a conta do cercado. Isso só vale no `srt-win`: no `mxc`, que roda como o próprio dono, a lista fica inteira.
- **O git funciona dentro do cercado** com um produto de outro dono. O `safe.directory` vai só no ambiente dos comandos do cercado e não muda a configuração do computador.
- **Mensagens claras:**
  - faltando o pacote do cercado, a mensagem diz o que instalar;
  - se uma permissão falha, a instalação avisa e sugere um projeto em `C:\Projetos`.
- **O erro 1314 não derruba mais o teste da trava:** só o caso do atalho é pulado. O GUIA-DO-WINDOWS ganhou três linhas: o erro 1314, o EPERM / "dubious ownership" e a primeira vez lenta.
- **Prova nova, só no Windows:** `prova-da-casa-cheia-do-windows` monta uma casa de mentira com 100 mil arquivos e confere três coisas:
  - um comando no cercado acaba em menos de 120 segundos;
  - o segredo de ensaio continua fechado;
  - o teste de verdade do cercado prova o Node, o Python e o git lá dentro.
- **O painel novo ("a Máquina"):**
  - mostra a torre das camadas, quem está trabalhando e as camadas já seladas (novo arquivo `seladas-data.js`);
  - se atualiza sozinho a cada 5 segundos, sem recarregar a página, e só redesenha quando algo mudou;
  - um agente que caiu aparece como "Um agente caiu — o CRONOS põe outro no lugar. Você não precisa fazer nada."; só o que precisa mesmo do dono pede a decisão dele;
  - cabe do celular à tela grande sem cortar texto.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`. No Windows, no PowerShell: `python -B "$HOME\Documents\VSCODE\Formacao-delta-11\v7\03-motor\ferramentas\instalar.py" --atualizar "$HOME\projetos\meu-produto"` (como no GUIA-DO-WINDOWS).
- Abra uma conversa nova depois de atualizar.
- O painel fica em `.delta-11/painel/painel.html`. Abra-o no navegador.

## Delta-11 v7.1.16 (2026-12-16) — as cinco issues abertas da Formação corrigidas, e o PIXEL olha produtos de verdade antes de desenhar

### Por que existe

- Havia cinco pedidos abertos na Formação (issues #2 a #6), todos achados em produtos reais dos alunos.
- No Codex, a reabertura de uma camada era barrada: o nome da tarefa apontava para uma pasta que ainda não existia (#2 e #4).
- O programa que anota os defeitos do Delta-11 abria de novo, como novidade, um defeito que já tinha sido corrigido (#3).
- A conferência da Camada 1 se confundia com coleções de direções antigas, de antes das regras novas (#5).
- O PIXEL não conseguia pôr imagens, fontes nem páginas grandes na pasta das amostras: o terminal dele não grava lá, e a ferramenta de escrever não serve para esses arquivos (#6).

### O que mudou

- **A reabertura funciona no Codex.** O ATLAS chama o CRONOS com o nome `quadro_<destino>__reabertura`. Esse nome vale mesmo com a pasta ainda inexistente, desde que a decisão de reabrir esteja escrita no quadro da camada de origem.
- **Defeito já corrigido não vira issue repetida.** O programa de defeitos olha também as issues fechadas:
  - se o defeito foi anotado antes da correção, ele é reconhecido como já resolvido;
  - se voltou depois da correção, abre uma issue nova com "Voltou depois da correção";
  - o defeito anotado em outro dia leva a data em que aconteceu.
- **Coleções antigas de direções são tratadas como história.** A conferência só avisa que elas existem. Ela cobra apenas a direção escolhida, que precisa ter `package.json` ou HTML.
- **Nova porta da caixa do produto: `amostra`.** O comando `python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py amostra <direção> <origem> [<destino>]` copia um arquivo ou uma pasta para `.delta-11/luz/amostras/<direção>/`. Funciona assim:
  - confere cada arquivo byte a byte;
  - a origem pode estar no produto, no temporário ou num commit (`<commit>:<caminho>`);
  - recusa segredos (`.env`, o cofre), `.git/`, `.claude/`, o resto de `.delta-11/` e o que fica fora do produto e do temporário;
  - pula `node_modules`;
  - só o PIXEL e o ATLAS podem usar;
  - vale no Claude Code e no Codex, no Mac, no Linux e no Windows.
- **O PIXEL vê antes de desenhar.** Antes de cada direção, ele baixa imagens reais das telas de produtos famosos que resolvem a mesma tarefa e as põe em `referencias/` da direção, pela porta `amostra`. O avaliador das direções também olha essas imagens.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`.
- Abra uma conversa nova depois de atualizar.

## Delta-11 v7.1.15 (2026-12-15) — no Windows, um agente do Codex que já terminou não volta mais a "trabalhando"

### Por que existe

- Na publicação da v7.1.14, a bateria do Windows reprovou uma vez em dois testes. Na segunda vez eles passaram.
- O primeiro mostrava um defeito de verdade. No Windows o relógio anda de 15 em 15 milésimos de segundo. Quando o agente chamado pelo Codex terminava no mesmo instante em que o ATLAS mandava um recado para ele, o agente voltava a aparecer como "trabalhando". Isso prendia o relógio do quadro e o aviso de quem está trabalhando.
- O segundo era um defeito só do teste da fila de testes: dois programas escreviam no mesmo arquivo ao mesmo tempo, e no Windows uma linha se perdia.

### O que mudou

- **A retomada de um agente do Codex não depende mais do relógio.** Na hora do recado, o Delta-11 anota se o agente estava trabalhando. Quando a resposta chega, ele só reabre o agente se o agente estava parado e nada mudou desde então.
- **O teste da fila de testes não perde mais anotações.** Cada programa de teste escreve no próprio arquivo.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`.
- Abra uma conversa nova depois de atualizar.

## Delta-11 v7.1.14 (2026-12-15) — a esteira de produto grande não é mais cortada aos 10 minutos e, se for cortada, deixa recibo

### Por que existe

- Defeito #1, mandado por um projeto em uso: num produto grande, a entrega soma a conferência dos tipos, milhares de testes, a sentinela e as fotos das telas, e isso passou de 10 minutos.
- O servidor do Delta-11 encerrava a esteira aos 600 segundos, no meio das fotos, à força e sem aviso. A esteira sumia sem dizer se a entrega tinha entrado e sem pedir a revisão.

### O que mudou

- **A esteira e a caixa do produto podem rodar até 1 hora**, o mesmo limite que o conector já dava. O terminal comum continua com 2 minutos de padrão e 10 de máximo.
- **Se mesmo assim passar do tempo, a esteira deixa recibo.** O servidor primeiro avisa a esteira para encerrar. Ela escreve, na tela e no relato, "RECUSOU: a esteira foi encerrada de fora … durante <o passo em que estava>; nada desta entrega entrou". Só 20 segundos depois o servidor encerra à força o que sobrou.
- **Se o aviso chega bem na hora do commit, a esteira termina o commit primeiro.** O commit é curto. Depois ela diz que a entrega entrou e o que ficou sem rodar.
- **Para entregar de novo:** basta entregar. Os testes que já passaram nesta versão do código não rodam outra vez.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`.
- Abra uma conversa nova depois de atualizar, porque o servidor do Delta-11 recarrega na conversa nova.

## Delta-11 v7.1.13 (2026-12-15) — todo o visual pelas bibliotecas, as contas de teste e o aviso da cobrança do GitHub

### Por que existe

- Algumas partes do produto (as caixas de seleção, por exemplo) saíam com a peça crua do navegador, sem a biblioteca de design escolhida, e destoavam do resto.
- Produto que chegava pronto ao Delta-11 mantinha partes primordiais feitas à mão (a tela de entrar, por exemplo), sem a garantia da biblioteca que já corrigiu os defeitos.
- Produto com login não tinha contas de teste padronizadas.
- Quando o GitHub não começava os testes por pagamento pendente, o agente tentava de novo e contava como reprovação.

### O que mudou

- **Definidas as bibliotecas, principalmente as de design, todas as partes do produto usam essas bibliotecas.** A regra está em todo construtor e no manual de design.
- **Peças novas na base, feitas com o Radix:** caixa de seleção, caixa de marcar, escolha entre opções, data, envio de arquivo e barra de rolagem.
- **A conferência de cada camada, da Camada 2 em diante, aponta o arquivo e a linha de cada peça crua do navegador** (`<select>`, `<dialog>`, caixa de marcar crua, `alert`) e a barra de rolagem sem o estilo do produto. Vale no Windows, no Mac e no Linux.
- **Produto que já existe:** na primeira camada, o Arquiteto lista as partes primordiais feitas à mão, e cada uma vira troca pela peça da biblioteca.
- **A regra nova vale para o que já passou:** os projetos que já passaram da Camada 2 vão dever as peças da biblioteca; o ATLAS reabre.
- **As contas de teste em todo produto com login:** `docs/contas-de-teste.md` com uma conta por papel, sem senha escrita; um programa de dados de teste que não duplica e não roda fora do ambiente local ou de teste; as senhas só no `.env`. A conta do revisor da loja só quando o produto vai para uma loja.
- **A cobrança do GitHub:** quando o teste nem começa por pagamento pendente ou limite de gastos, a esteira não tenta de novo, não conta como reprovação e avisa o dono de que só ele resolve, em github.com → Settings → Billing and plans.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`.
- Abra uma conversa nova depois de atualizar: a conversa antiga não lê os manuais novos.

## Delta-11 v7.1.12 (2026-12-15) — o protótipo do produto inteiro, um PIXEL mais criativo e os modelos do Codex sempre conferidos

### Por que existe

- O protótipo da Camada 1 mostrava só uma parte do produto, e o dono não conseguia ajustar em rodadas até ficar do jeito dele.
- As direções do PIXEL saíam parecidas entre si e com cara de "feito por IA".
- No Codex, numa conversa retomada depois de atualizar o Codex, o PIXEL ficava preso no modelo antigo, calado.

### O que mudou

- **O protótipo mostra o produto inteiro, com rodadas de ajuste.** Em `rodadas.md`, a lista `## O que o produto faz`; toda direção tem o mesmo conteúdo, e a conferência cobra a lista.
- **A criatividade do PIXEL:**
  - uma lista de clichês proibidos no manual de design (o que denuncia "feito por IA"), no produto novo;
  - um sorteio a cada direção: estilo, paleta, par de fontes e disposição tirados por programa (`caixa-do-produto.py olhar sorteio <direção>`), sem repetir entre as direções;
  - a avaliação pelas fotos numa conversa nova do PIXEL, com quatro notas de 0 a 10; nota abaixo de `nota_min` volta ao PIXEL, até `avaliacoes_max` vezes, e aí o dono decide vendo;
  - a conferência da Camada 1 cobra o sorteio, as fotos e as notas. No Windows, a foto e a nota só informam.
  - Os projetos que já passaram da Camada 1 vão dever o sorteio, as fotos e as notas: o ATLAS reabre.
- **Os modelos dos papéis do Codex, sempre conferidos.** Na conversa retomada, o motor pergunta ao Codex do computador a versão dele (`codex --version`); se ela bate com a lista de modelos da conta, os papéis recebem o modelo mais novo. Quando não dá para conferir, a abertura avisa o porquê e o que fazer, em vez de ficar calada.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`.
- Abra uma conversa nova depois de atualizar: a conversa antiga não lê os manuais novos.
- No Codex: `codex --version` tem de dizer 0.175.0 ou mais.

## Delta-11 v7.1.11 (2026-12-13) — o Codex de volta, igual ao Claude Code, e o PIXEL obcecado pelo design em todas as telas

### Por que existe

- O Codex estava parado desde 28/11. Esta versão o traz de volta, com a porta dele igual à do Claude Code.
- Num produto real, o PIXEL do Codex desenhou telas feias: as fontes sumiram, a logomarca virou texto, os cantos ficaram quadrados. E as telas secundárias saíam com menos cuidado que a principal. Esta versão dá ao PIXEL o olho de designer e o mapa de todas as telas e de todos os estados, nas duas portas.

### O que mudou

- **No Windows, o `.codex` não vira mais um arquivo vazio.** O cercado do Windows protege um lugar proibido que ainda não existe criando ali um arquivo vazio, e ele ficava; depois, a instalação do Codex não conseguia criar a pasta. Agora o último comando do cercado a terminar apaga esse arquivo vazio (enquanto outro roda, ele continua segurando o lugar).
- **Os testes antes de gravar e de enviar rodam todos ao mesmo tempo**, e o que já passou com os mesmos arquivos não roda de novo.
- **O Codex de volta, a partir da 0.175.0.** O instalador pede essa versão. Ele avisa quando a configuração do dono ainda tem `approval_policy = "untrusted"`, que o Codex aposentou, e lembra o `codex doctor`.
- **A trava e o aviso de abertura param a ação se quebrarem** (`onFailure: "block"`). Antes, um vigia quebrado no Codex deixava tudo passar.
- **O Codex recebe os mesmos vigias do Claude Code**, incluindo o aviso de defeitos do Delta-11 (no início, a cada mensagem e no fim da resposta). Uma conferência nova acusa quando um vigia é ligado numa porta e falta na outra.
- **Os nomes novos das ferramentas de agentes do Codex** (`stop_agent`, `post`, os prefixos colados) são lidos.
  - Uma chamada só de revisão, que não roda, não conta como ação.
  - Uma ferramenta de agente com um prefixo desconhecido é barrada.
  - As conversas voltadas atrás e as guardadas compactadas também são achadas.
- **As instruções pessoais do dono no Codex** (o `AGENTS.md` da casa do Codex) não mandam nos agentes chamados: cada agente diz que ali vale a página dele. O ATLAS continua lendo as instruções pessoais, nas duas portas.
- **`.agents/`, a pasta de skills do Codex**, fica protegida como `.codex/` e não conta como mudança do produto.
- **O modelo de cada agente não fica mais congelado na instalação.** A atualização troca o modelo antigo do motor pelo de agora e mantém o que o dono trocou à mão (o registro fica em `modelos-do-motor.txt`).
- **O mesmo esforço de raciocínio nas duas portas** para cada família de agente. O PIXEL roda no Opus, com esforço alto.
- **O PIXEL obcecado pelo design.** Uma base de consulta nova em `modelos/`, com 6 manuais `design-*.md`:
  - a beleza é o produto;
  - **no produto que já existe, a cara é intocável**: a logomarca, as fontes, as cores, os cantos e os temas ficam; a referência empresta só a disposição;
  - no produto novo, nada da cara de "feito por IA";
  - percepção, sistema de cores e espaços, interações, acessibilidade e conversão;
  - a crítica de designer na foto da tela antes de entregar.
- **Todas as telas e todos os estados** (`design-estados-e-telas-completas.md`):
  - o mapa de todas as telas da tarefa antes de desenhar;
  - os quatro desfechos de cada ação: deu certo, deu errado, desistiu, demorou;
  - os estados de dado: vazio, carregando, falha, parcial, cheio, sem acesso, sem internet;
  - os estados por tipo de produto;
  - qual peça de aviso usar;
  - na amostra, cada estado abre sem mexer no código (`?estado=vazio`);
  - as telas secundárias com o acabamento da principal.
- **As fontes e a logomarca conferidas por programa.** A conferência das direções diz FALTA quando uma fonte citada no estilo não é carregada por nada. Num produto que já existe, ela também diz FALTA quando as fontes ou a logomarca do original sumiram.
- **Os testes do Codex de volta ao dia a dia:** eles rodam na gravação e nos testes dos três sistemas.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`.
- Abra uma conversa nova depois de atualizar: a conversa antiga não lê os manuais novos.
- No Codex: `codex --version` tem de dizer 0.175.0 ou mais. Depois, confie na pasta e aprove os vigias em `/hooks`.

## Delta-11 v7.1.10 (2026-12-12) — entregas mais rápidas, nenhum problema escondido e o time avisando os defeitos do próprio Delta-11

### Por que existe

- O ATLAS de um produto real anotou 18 pontos em que o próprio Delta-11 atrasava o time (57 entregas num dia, 47 recusadas). Esta versão
  corrige todos os que eram do Delta-11.
- Uma leitura do repositório inteiro achou sobras e textos desatualizados. Saíram ou foram acertados.

### O que mudou

- **Uma recusa traz todos os problemas.** A esteira não para mais no primeiro: as conferências que não dependem umas das outras (arquivos,
  território, peças, testes, segredos) voltam juntas, numeradas.
- **Teste que já passou não roda de novo.** O resultado fica guardado pela versão do código: a entrega que volta da revisão do Inspetor, ou
  que recomeça porque uma anotação do time entrou no meio, só monta (quando há `publicar:`).
- **O aval antes de entregar.** `sh esteira <seu-nome> --impressao <teste>` mostra a linha `Aval: <teste> <impressão>` e grava a diferença
  em `.rascunho/`. Ele responde `MOSTROU`: nada entra.
- **A atualização não desfaz aprovações.** O aval antigo de um teste que não mudou é convertido; a gravação do próprio motor não derruba a
  aprovação do Inspetor.
- **Quem constrói roda os testes antes de entregar**, com o comando exato na instrução, e `Entrego junto:` está na instrução de todo
  construtor.
- **Agente que cai não fica "trabalhando".** A caixa do produto dá sinal de vida durante comandos longos (no Mac e no Linux); só o CRONOS
  fecha a linha de quem caiu, escrevendo `substituído` no quadro, e ela sai do painel; queda sem substituto aparece como "o CRONOS põe
  outro no lugar; você não precisa fazer nada".
- **O painel mostra o nome do produto** (`.delta-11/nome-do-produto.txt`) e o gasto e o peso que estavam na página `estado.html`, que saiu.
- **Quem já traz a cara do produto** aprova uma direção só, com o caminho (uma pasta dentro de `referencias/`) e as palavras dele na Luz.
- **Padronizador e tipos:** a candidata também passa pelo padronizador; o Biome cobre toda pasta de código; `conferir-tipos:` aceita uma
  linha por conferidor (por exemplo, `deno check` para a parte em Deno).
- **Testes mais firmes com a máquina cheia:** a base pronta nasce com tempos-limite folgados, e a esteira roda mais uma vez o teste que só
  estourou o tempo (se passar, a entrega entra com o alerta de teste instável).
- **As fotos das telas em subpastas** são guardadas, a conferência diz de onde vêm e cobra a foto de cada estado de tela declarado.
- **A conta das devoluções do Inspetor** é por arquivo, igual na esteira e na conferência.
- **O ATLAS não tem mais limite de palavras** na página dele.
- **Pedido de correção ao repositório oficial.** Quando o time acha um defeito do próprio Delta-11, ele anota em silêncio; o ATLAS pergunta
  no máximo uma vez por dia, numa pausa, só com defeito novo (Sim, Não, Sempre sim, Nunca). Só com o sim o pedido sai, sem nada do produto,
  do usuário nem segredo. A pergunta traz o texto exato que vai sair e diz que o repositório é público. O pedido que chega ganha sozinho a
  etiqueta `vindo-do-delta-11`.
- **Sobras que saíram:** o registro da versão 1 das regras, as conferências a mão, código sem uso e o `novo-produto-v7.sh` (use o
  `instalar.sh`). Textos acertados: 18 agentes, o Linux roda.
- **O repositório dos alunos leva só as regras e o motor** (`v7/02-regras` e `v7/03-motor`).

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`.
- Se a sua pasta da Formação é anterior à v7.1.6, rode antes `git pull` dentro dela (as versões antigas do instalador não baixam sozinhas).
- Para quem mantém: cada lei do processo que roda por programa agora nomeia o teste que a provoca, e a gravação recusa a lei que ficar sem ele. O teste do vigia de fora passou a rodar em toda gravação.

## Delta-11 v7.1.9 (2026-12-08) — os defeitos que o time achou construindo um produto de verdade

### Por que existe

- O time do Delta-11, construindo um produto real até a Camada 6, anotou os defeitos do motor que encontrou pelo caminho. Esta versão
  corrige todos os que eram do motor.

### O que mudou

- **A conferência das telas roda de verdade.** Ela acha o tipo do produto na Luz também quando ele está na linha de baixo do título, e
  reconhece as telas marcadas no jeito `{ 'data-tela': 'x' }`.
- **O código sai formatado no padrão.** O passo que formata o código (o padronizar) agora roda na pasta do produto.
- **As devoluções do Inspetor não se perdem.** Uma devolução escrita com o motivo depois do nome do arquivo conta e barra a entrega; a
  recusa deixa o pedido de revisão, com as devoluções listadas, para o Inspetor conferir a correção.
- **O aval de um teste vale só para o conteúdo que foi avaliado.** A linha é `Aval: <teste> <impressão>`, que a esteira mostra; mudou o
  teste de novo, pede aval novo. A diferença fica em `.rascunho/`, para quem dá o aval ler.
- **Chave secreta escrita no código não sobe.** Novos formatos (Resend, SendGrid, Mercado Pago) e qualquer valor com cara de chave numa
  variável de segredo. O cofre aceita segredo de várias linhas (uma chave PEM).
- **O painel diz a verdade.** Agente que caiu não fica "fazendo" para sempre; "pronto para entregar" não conta como concluído; o alerta de
  queda sai quando um CRONOS novo assume; as palavras livres do CRONOS são lidas.
- **O Inspetor escreve os roteiros dele em `.rascunho/`**, os estudos do ATLAS não contam como produto, uma camada reaberta não é acusada
  pelo trabalho parado da de cima, e o ATLAS escreve no rascunho da conversa.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`.
- Se a sua pasta da Formação é anterior à v7.1.6, rode antes `git pull` dentro dela (as versões antigas do instalador não baixam sozinhas).

## Delta-11 v7.1.8 (2026-12-05) — testes nos sistemas certos, o Linux, o que não sobe ao GitHub e as camadas que já passaram

### Por que existe

- **O teste do GitHub era só no Linux.** O produto de um aluno pode ser feito para o Mac ou para o Windows, mas a máquina do
  GitHub [o GitHub Actions, o fiscal de fora que testa cada envio] que conferia o produto era sempre Linux.
- **O Delta-11 não rodava no Linux.** O instalador recusava quem tinha um computador Linux.
- **Coisas que não deviam iam ao GitHub.** Nada impedia uma chave secreta ou um comentário com trechos da conversa com o
  agente de subir junto com o código.
- **Regra nova não valia para o que já tinha passado.** Num projeto atualizado do 6 para o 7, o time já estava na Camada 3,
  mas os 3 a 5 protótipos da Camada 1 nunca tinham sido feitos, e nada avisava.

### O que mudou

- **Cada produto diz para quais sistemas é feito.** O `esteira-comandos.txt` ganha a linha `sistemas:` (linux, mac,
  windows). Site, loja ou serviço na internet: linux. App de Mac: mac. Programa de computador: o dono escolhe. Sem a linha,
  a esteira recusa, e o ATLAS decide pelo tipo do produto ou pergunta ao dono. O teste do GitHub roda numa máquina de cada
  sistema da linha.
- **Sem o GitHub ligado, a publicação espera.** Sem conta, sem o repositório ou sem o login do GitHub, o produto não é
  publicado e o time é avisado. Para algo pequeno, o dono pode liberar escrevendo `.delta-11/publicar-sem-github.md`.
- **O Delta-11 roda no Linux.** Precisa da caixa de areia do Linux: `sudo apt install bubblewrap socat`. O WSL continua
  recusado: no Windows, use o Windows direto.
- **Segredo e lixo de conversa não sobem.** A esteira recusa o envio com chave secreta (das contas mais usadas, do cofre ou
  do `.env`) e com comentário no código que fala da conversa ("conforme combinado", "o dono pediu"...). Se o repositório
  do GitHub estiver público, o time é avisado.
- **Toda atualização confere as camadas que já passaram, pelas regras de agora.** O que faltar, o ATLAS conta ao dono e
  reabre a camada, e a esteira trava as camadas seguintes até lá.
- **Toda versão do Delta-11 é testada no Linux, no Mac e no Windows antes de chegar a você.** Se um dos três reprova, a versão
  não sai naquela hora: o ponto que falhou volta para corrigir, e ela é testada de novo nos três até passar.
- **Reprovou no GitHub, o time corrige e tenta de novo.** No seu produto, quando o teste do GitHub reprova, o sistema e o passo que
  falharam voltam ao time, que corrige e entrega de novo; a próxima entrega aprovada publica tudo junto. Você só é chamado se
  reprovar 3 vezes seguidas (`publicacao_rodadas_max`).
- **O Windows não quebra mais por causa de um acento ou de um travessão.** Todo programa do Delta-11 escreve no mesmo alfabeto
  (UTF-8) em qualquer sistema, e uma trava impede que um programa novo nasça sem isso.

### Como testar

- Atualize o projeto: `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto`.
- Abra a conversa: se faltar a linha `sistemas:` ou alguma camada estiver devendo, o ATLAS conta e trata antes de seguir.

**O que é:** a história das versões do Delta-11 contada em texto: por que cada versão existe, o que mudou e como testar.
Complementa o histórico do git, sem substituí-lo.

**Onde vive:** `CHANGELOG.md`, na raiz da Formação. Até a v7.1.0 ele morava em `.delta-11/CHANGELOG.md`, a pasta do
sistema da 6.4.1; com a 6.4.1 no ramo `v6`, ele veio para a raiz e conta a história do Delta-11 v7. A da 6.4.1 e das
versões anteriores continua no ramo `v6`.

**Regra de manutenção:** cada entrada fica como foi publicada. Correções vão numa entrada nova.

---

## Delta-11 v7.1.7 (2026-12-05) — a publicação espera o GitHub aprovar

### Por que existe

- **O teste do GitHub chegava tarde.** Com o produto ligado ao GitHub, uma máquina do GitHub [o GitHub Actions, um fiscal de
  fora que testa cada envio] já testava cada mudança, mas o produto ia ao ar antes do resultado. Se o teste de lá reprovasse,
  a versão já estava publicada.

### O que mudou

- **Só vai ao ar o que o GitHub aprovou.** O teste no seu computador continua barrando antes de gravar. Depois do envio, a
  publicação espera o teste do GitHub: aprovou, publica a mesma montagem que foi testada; reprovou, o teste roda de novo uma
  vez (para separar falha da máquina do GitHub de defeito); reprovou de novo, não publica e o time é avisado.
- **O agente não fica preso esperando.** A entrega termina na hora; quem espera o GitHub é um programa à parte, e o resultado
  aparece para o time na abertura da conversa.
- **Envio que falha é tentado de novo**, 3 vezes. Se não der, não publica: vai tudo junto na próxima entrega.
- **Sem o GitHub ligado**, nada muda: publica na hora, como antes.

---

## Delta-11 v7.1.6 (2026-12-05) — a atualização substitui e faz o computador inteiro

### Por que existe

- **Uma pasta de 6,8 GB esquecida.** Quem passou um projeto do Delta-11 6 para o 7 ganhou uma gaveta [`.delta-11/anterior-v6/`,
  a pasta onde a versão antiga ficava guardada] que nunca era apagada. Num projeto real, ela tinha 6,8 GB, quase tudo cópias
  inteiras do projeto que os agentes da versão 6 usavam. O espaço do computador acabava sem ninguém saber por quê.
- **Projeto esquecido na versão velha.** A atualização era feita projeto por projeto. Quem tinha vários projetos deixava alguns
  para trás, com a versão antiga e as sobras dela.

### O que mudou

- **A atualização substitui.** Instalar, atualizar ou passar de versão não deixa nada do Delta-11 anterior no computador. A
  versão antiga é guardada no git [o histórico de versões do projeto] antes, e a volta atrás é por ele.
- **Toda atualização faz o computador inteiro.** O mesmo comando de sempre traz a versão nova sozinho, acha **todos** os
  projetos com o Delta-11, de qualquer versão (da 3 à 7), mostra a lista, pede um "pode" só e põe todos na versão nova.
  Projeto em versão antiga passa para a 7 junto. Primeiro limpa, depois atualiza: disco cheio de sobra velha não trava mais.
- **As sobras das versões antigas saem.** Cópias de segurança antigas, o vigia antigo que ligava sozinho com o Mac e os
  restos das portas que saíram em 28/11.
- **Cópia de agente esquecida não fica.** Uma cópia de candidata parada há mais de um dia vira um ramo no git, e a pasta sai.

### Como testar

- `bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto --ensaio` mostra a lista do que
  seria feito, sem mudar nada.

---

## Delta-11 v7.1.5 (2026-12-03) — a conferência do GitHub para de falhar, e o dono recebe a lista das ferramentas e contas

### Por que existe

- **Os e-mails "Run failed: esteira".** Todo produto ligado ao GitHub recebia um desses e-mails a cada envio de código. O
  BACK copiava para o produto a conferência do GitHub [a segunda opinião que confere cada mudança numa máquina do
  GitHub], mas a caixa do produto [a trava que só deixa o Delta-11 rodar no sistema em que foi instalado] recusava a
  máquina do GitHub, que é Linux. Ela só aceitava com uma opção do instalador (`--automacao`) que ninguém mandava usar.
- **O mapa das contas.** No fim do projeto, nenhum documento dizia ao dono, em palavras simples, quais serviços mantêm o
  produto de pé, de quem é cada conta, quanto custa e o que acontece se parar de pagar.

### O que mudou

- **A conferência do GitHub funciona sozinha.** O Delta-11 não instala no Linux, então o único Linux que abre um
  produto é a máquina de conferência do GitHub: lá a caixa passa a aceitar o produto instalado no Mac ou no Windows. Fora
  do Linux, nada abre essa passagem. A opção `--automacao` continua existindo, só para pôr a conferência já na instalação.
- **A lista das ferramentas e contas (`docs/ferramentas-e-contas.md`).** Uma linha por serviço, conta ou gasto de fora:
  para que serve, de quem é a conta, onde entrar, quanto custa e quando renova, o nome da senha no cofre e o que acontece
  se parar de pagar. O BACK escreve a linha no mesmo trabalho em que liga o serviço e testa que ele responde, e a Camada 7
  só sela com a lista completa.

### Onde foi provado

- **Mac:** a bateria inteira do Delta-11 passou em 2026-12-03 (instalador, servidor, esteira, regras e agentes).
- **Windows:** a bateria inteira passou numa máquina Windows do GitHub em 2026-12-03.

### Como atualizar

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git pull
bash instalar.sh --atualizar ~/projetos/meu-produto  # leva os consertos a cada produto que já tem o Delta-11
```

Num produto que já recebia os e-mails "Run failed", a atualização basta: o próximo envio passa pela conferência.

### Commits desta versão

O commit que acrescenta esta entrada leva a marca `v7.1.5`.

---

## Delta-11 v7.1.4 (2026-12-03) — a 7.1 instala no Windows, e o painel abre uma aba só

### Por que existe

- **Windows.** Na v7.1.3 o README mandava quem usa Windows ficar na 6.4.1: a 7.1 não instalava lá. Antes de instalar, o
  instalador confere a trava rodando um teste, e esse teste quebrava no Windows ao apagar uma pasta `.git` de teste (o
  Windows protege os arquivos que o git grava). A mesma rodada de testes achou mais defeitos só do Windows.
- **O painel.** No Mac mini, o painel do dono abriu três abas novas do Chrome em 7 minutos, com o mesmo aviso. O vigia [o
  programa que roda sozinho a cada 2 minutos] tomava por novo um aviso velho e abria uma aba a cada aviso.

### O que mudou

**Windows**
- **A 7.1 instala no Windows.** O teste da trava não apaga mais a pasta `.git`: tira-a do lugar.
- **As portas do ATLAS respondem com acento certo.** A resposta sai sempre em UTF-8; no Windows saía na codificação
  antiga do sistema e chegava estragada.
- **O terminal de olhar do ATLAS e do CRONOS roda no Windows.** O cercado [a caixa onde os comandos dos agentes rodam
  presos] não tinha permissão nem de ler a pasta do produto nesse modo, e não começava.
- **A busca das peças prontas** (npm e pip) lê a resposta em UTF-8: no Windows, um emoji na descrição de um pacote
  derrubava a leitura.

**O painel**
- **O aviso de trabalho parado só volta** quando a própria tarefa parada muda. Outra tarefa da camada andando não conta.
- **O painel abre no máximo uma vez a cada 8 horas por produto**, quer o pedido venha da conversa, quer do vigia. Entre
  uma abertura e outra, o vigia só manda a notificação, e a aba aberta mostra o aviso sozinha.

**Em todo sistema**
- **Arquivo com acento no nome conta** nas palavras do produto e na conferência do que ficou fora da esteira. Antes, o
  git devolvia `café.md` como `"caf\303\251.md"`, e ele ficava de fora.

### Onde foi provado

- **Mac:** a bateria inteira do Delta-11 passou em 2026-12-02.
- **Windows:** a bateria inteira passou numa máquina Windows do GitHub (Windows Server 2025) em 2026-12-03, com a
  instalação de verdade numa pasta com espaço e acento ("Meu Produto Açaí"). Ainda falta a prova num Windows 11 com uma
  conversa de verdade com o ATLAS.

### Como testar e atualizar

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git pull
bash instalar.sh --atualizar ~/projetos/meu-produto  # leva os consertos a cada produto que já tem o Delta-11
```

No Windows, siga o [`v7/03-motor/GUIA-DO-WINDOWS.md`](v7/03-motor/GUIA-DO-WINDOWS.md). Quem está na 6.4.1 no Windows
pode continuar nela, no ramo `v6`.

### Commits desta versão

O commit que acrescenta esta entrada leva a marca `v7.1.4`.

---

## Delta-11 v7.1.3 (2026-11-30) — o Windows ainda não instala a 7.1, e os textos apontam o ramo `v6`

### Por que existe

O teste numa máquina Windows do GitHub, em 2026-11-30, mostrou que a v7.1 não instala no Windows: antes de instalar, o
instalador confere a trava, e essa conferência falha lá. E dois textos do v7 ainda diziam que a 6.4.1 morava na mesma
pasta, o que deixou de ser verdade na v7.1.1.

### O que mudou

- **No Windows, use a 6.4.1 por enquanto** (`git fetch` e `git switch v6`, na pasta da Formação). O `README.md` diz isso
  na tabela de onde o Delta-11 roda. A correção do Windows vem numa próxima versão.
- **O guia do Windows** (`v7/03-motor/GUIA-DO-WINDOWS.md`) diz que a 6.4.1 está no ramo `v6` e como chegar nela.
- **O instalador do motor**, num sistema que não é o Mac nem o Windows, manda para o ramo `v6`.
- **No ramo `v6`, o `instalar.sh` da 6.4.1 não mexe mais no `.gitignore` da pasta da Formação.** A proteção vai para o
  arquivo de exclusões do próprio computador (`.git/info/exclude`), e o `git pull` deixa de reclamar por causa dela.

### Como testar e atualizar

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git pull
```

No Mac, nada muda no jeito de usar: `bash instalar.sh ~/projetos/meu-produto`.

### Commits desta versão

O commit que acrescenta esta entrada leva a marca `v7.1.3`.

---

## Delta-11 v7.1.2 (2026-11-30) — o instalador oficial é o `instalar.sh`

### Por que existe

O instalador oficial do Delta-11 é o `instalar.sh`, e esse nome não muda de uma versão para outra. Na v7.1.1, o ramo
principal tinha o instalador do v7 com outro nome (`novo-produto-v7.sh`), e quem rodava o `instalar.sh`, como sempre fez,
não achava o arquivo.

### O que mudou

- **O `instalar.sh` instala a 7.1.** Ele cria um produto, atualiza um produto e passa um projeto da 6.4.1 para o v7, com as
  mesmas opções de antes.
- **O nome antigo `novo-produto-v7.sh` ainda funciona:** ele avisa do nome novo e repassa tudo para o `instalar.sh`. Ele sai
  numa próxima versão.
- No ramo `v6`, o `instalar.sh` continua sendo o da 6.4.1.
- O Delta-11 v7 em si não mudou: as pastas `v7/02-regras` e `v7/03-motor` são as mesmas da v7.1.0.

### Como testar e atualizar

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git pull
bash instalar.sh ~/projetos/meu-produto              # cria um produto
bash instalar.sh --atualizar ~/projetos/meu-produto  # atualiza um produto que já tem o Delta-11
```

### Commits desta versão

O commit que acrescenta esta entrada leva a marca `v7.1.2`.

---

## Delta-11 v7.1.1 (2026-11-30) — a 7.1 é a versão oficial e a 6.4.1 vai para o ramo `v6`

### Por que existe

A página principal da Formação trazia dois sistemas na mesma pasta: a 6.4.1, apresentada como o padrão, e a 7.1, como
opcional. Quem chegava, pessoa ou IA, via duas versões e seguia o instalador da 6.4.1, que era o passo principal da página.

### O que mudou

- **A 7.1 é a versão oficial.** O ramo principal (`main`) traz só o Delta-11 v7: as pastas `v7/02-regras` e
  `v7/03-motor`, o instalador `novo-produto-v7.sh`, este registro e o `README.md`.
- **A 6.4.1 está congelada no ramo `v6`.** Não recebe mais novidades. Os arquivos dela (`instalar.sh`, `novo-projeto.sh`,
  `sincronizar.sh`, `CLAUDE.md`, `GUIA-DO-COMANDANTE.md`, a pasta `.delta-11/` e os outros) saíram do ramo principal e
  continuam inteiros no ramo `v6` e na marca `v6.4.1`.
- **Um instalador só:** o `novo-produto-v7.sh`.
- **O registro de mudanças veio para a raiz** (`CHANGELOG.md`).
- **O `.gitignore` ficou só com o que vale para esta pasta:** segredos, sobras do sistema e do editor, dependências.
- O Delta-11 v7 em si não mudou: as pastas `v7/02-regras` e `v7/03-motor` são as mesmas da v7.1.0.

### Como testar e atualizar

**Quem está na 7.1** atualiza como sempre:

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git pull
```

**Quem quer continuar na 6.4.1:**

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git fetch
git switch v6
```

Se um comando do git reclamar de mudanças locais, é o instalador ou o monitor da 6, que gravam arquivos nesta pasta:
rode `git stash` e repita o comando.

### Commits desta versão

O commit que acrescenta esta entrada tira a 6.4.1 do ramo principal e leva a marca `v7.1.1`. O ramo `v6` parte do último
commit só da 6.4.1, com um aviso no começo do `README.md` dele.

---

## Delta-11 v7.1.0 (2026-11-30) — o design é o produto, o ATLAS resolve o caminho e só o Claude Code

### Por que existe

A v7.0 levava o produto pelas 7 camadas, mas o primeiro produto real mostrou três problemas. O time parava esperando o
dono em passos que ele já tinha decidido. As telas saíam funcionando, mas abaixo do que um cliente aceita, e design não
é detalhe: design é o produto. E o sistema pesava com portas de IA que quase ninguém usava. A v7.1 corrige os três.

### O que mudou

- **Só o Claude Code.** Saíram as portas do Kimi, do Kilo e do MiniMax e a troca de IA (`--ia` e os perfis de outras
  IAs). A porta do Codex continua instalada, parada até uma próxima versão. Num produto que tinha as portas velhas, a
  atualização avisa o que ficou velho na pasta e não apaga nada do projeto.
- **O ATLAS resolve o próprio caminho.** Ao bater num "não", ele tenta outros caminhos antes de chamar você. O que você
  aprova, ele roda: você não digita comando. Ele conta o andamento em três linhas, só quando há novidade. Só ele roda
  fora da caixa de areia e lê o cofre e os `.env` do produto; os construtores continuam presos nela.
- **Peças prontas.** Cada tipo de produto tem uma base pronta e um cardápio de peças. O papel novo PESQUISADOR procura a
  peça mais usada hoje para o que a base não cobre.
- **O design é o produto.** O PIXEL é o dono da experiência. Na primeira conversa (a Luz), num produto com tela, ele faz
  de 3 a 5 protótipos que funcionam, feitos com as mesmas peças do produto, e o ATLAS os abre no seu navegador: você
  escolhe vendo e pede mudanças na hora, como numa conversa de desenho. A direção aprovada vira o começo do produto, sem
  ser refeita: na Camada 2 ela entra pela esteira, revisada pelo Inspetor. Num produto que já existe, os protótipos
  nascem de uma cópia dele, e só as telas que mudaram entram.
- **O teste das telas.** Da Camada 3 em diante, a esteira clica cada tela, tira fotos no computador e no celular e conta
  os cliques de cada tarefa.
- **O painel volta.** O "Centro de comando" abre ao começar a conversa e quando algo pede você.
- **"Pronto" é o automático ligado e você testou**, sem tempo de espera fixo.
- **Menos regra.** O Selador bloqueia só por uma lista fechada de seis casos; todo outro relato é achado. As regras do
  time foram cortadas pelo que é fronteira, resultado ou separação de papéis.

### O que precisa

- O **Node** (22.12 ou mais nova) já na primeira conversa de um produto com tela: é nele que o ATLAS instala, uma vez só,
  as peças dos protótipos.

### Como testar e atualizar

A v7.1.0 passou em todos os testes automáticos do Delta-11 no Mac: o vigia das regras (57 fontes, 17 páginas), a
montagem dos 18 agentes, a conferência (62 casos), o vigia (79 quebras plantadas), a trava (468 casos), a esteira, o
instalador, os motores e o servidor. Também passou por uma simulação de ponta a ponta dos protótipos: a instalação única,
três direções, uma tela com dados de exemplo e a direção escolhida montando dentro do produto.

**Ainda sem prova:** o Windows de verdade na v7.1, e a esteira recebendo uma direção inteira num produto real. Estas
duas provas vêm na próxima versão.

Para atualizar um produto do v7, depois de atualizar esta pasta:

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git pull
bash novo-produto-v7.sh --atualizar <pasta-do-produto>
```

Depois, abra uma conversa nova no produto.

### Commits desta versão

O commit que acrescenta esta entrada publica as pastas `v7/02-regras` e `v7/03-motor` e leva a marca `v7.1.0`. A origem
é a oficina `construcao-delta-11`; o hash da fonte está na mensagem do commit.

---

## Atualização do v7 (2026-11-25) — Codex como ATLAS, no Orca e na linha de comando

### Por que existe

A distribuição ainda continha o motor anterior às portas atuais do Codex. Esta atualização leva o pacote atual de regras e motor e corrige incompatibilidades comprovadas com o Codex 0.172.0, mantendo as autorizações por papel e a proteção do produto.

### O que mudou

- O instalador oferece as portas atuais do v7, incluindo Codex, Kimi e Kilo, preserva configurações pessoais e separa confiança da pasta de confiança dos hooks. O pacote é o mesmo usado pela oficina; o v6.4.1 mantém seu funcionamento.
- O ATLAS recebe orientação correta de inicialização e diagnóstico. A ausência do aviso inicial exige conferência, sem presumir uma aprovação pendente.
- Os nomes reais das ferramentas e os eventos de agentes do Codex são reconhecidos. Como a mensagem V2 chega cifrada ao vigia, o CRONOS declara o quadro pelo nome da tarefa, por exemplo `quadro_camada_2__retomada`; a pasta deve existir, ser única e ter nome canônico. A identidade retornada é usada na retomada e no encerramento.
- O relógio acompanha atividade comprovada e deixa de anunciar linhas históricas já substituídas por conclusão posterior.
- O controle `cua_repl` é conferido por uma gramática restrita. Observar e interagir continuam diferentes; aplicações, papéis e prazo de autorização permanecem limitados. JavaScript dinâmico e operações desconhecidas são recusados.
- A distribuição também recebe os componentes de proteção e instalação que sustentam essas portas. No Linux e WSL, o instalador recusa; no Windows direto, segue o guia `v7/03-motor/GUIA-DO-WINDOWS.md`. O novo ensaio real de Codex desta atualização ocorreu no macOS.

### Como testar e atualizar

As verificações incluem os testes `testar-config-codex.py`, `testar-codex-agentes.py`, `testar-cua-repl.py`, `testar-codex.py` e `testar-trava.py`, em `v7/03-motor/ferramentas/`, além da instalação, do servidor, da esteira e dos demais motores. A implementação passou em 819 casos focados; as proteções de publicação voltam a conferir a árvore que entra no histórico.

Em sessões novas reais no macOS: aviso inicial; leitura e escrita permitidas; recusa de escrita proibida; CRONOS chamado, retomado e encerrado com registro correto; operação da Calculadora por CUA. Codex independente pela linha de comando também passou. No ambiente ensaiado, o serviço de acesso ao navegador do CUA estava indisponível. Mensagem cifrada não comprova a exceção textual de reabertura durante medição da Camada 7; essa exceção permanece recusada. O vigia periódico autônomo para programas sem agendamento não foi acrescentado nesta atualização.

Para atualizar um produto, depois de atualizar esta pasta com `git pull`:

```bash
bash novo-produto-v7.sh --atualizar <pasta-do-produto>
```

Abra uma conversa nova e confirme o aviso inicial e o relógio. Aprove somente o que o programa efetivamente mostrar como pendente. O instalador não concede confiança pelo usuário.

### Commits desta atualização

O commit que acrescenta esta entrada publica o pacote distribuível. A origem é a correção de compatibilidade Codex registrada como N-024 na oficina `construcao-delta-11`; o hash da fonte é indicado no corpo desse commit. Os planos e registros privados da oficina não fazem parte da distribuição.

---

## Delta-11 v7 chega à pasta da Formação (2026-11-11) — o v6.4.1 continua como está

### Por que essa versão existe

O Delta-11 v7 (um sistema novo, em que o produto começa por uma conversa com o ATLAS) ficou pronto para ser usado.
Ele usa a mesma pasta `.delta-11/` do v6, mas é outro sistema. Sem cuidado, o `sincronizar.sh` do v6 trocaria o
`CLAUDE.md` de um produto do v7 e poria os vigias antigos ao lado da trava nova.

### O que mudou para quem está no v6

Quase nada. Seus projetos, o `d11`, o `novo-projeto.sh` e o `instalar.sh` seguem iguais.

- O `sincronizar.sh` e o `monitor-delta11.sh` agora **pulam** produtos do v7 (a marca é `.delta-11/motor/VERSAO`
  com `"delta11": "v7"`, ou a pasta `.claude/hooks/delta-11/`). Eles também pulam qualquer coisa dentro de uma pasta
  chamada `construcao-delta-11/`.
- O `sincronizar.sh` agora reconhece a pasta `v7/` e o `novo-produto-v7.sh` como arquivos do sistema: o seu clone
  da Formação não é tratado como projeto.

### Como começar um produto no v7

```bash
bash novo-produto-v7.sh ~/projetos/meu-produto
```

No Mac, com o Claude Code no terminal ou no VS Code. No Linux ainda com limites (o código do produto roda sem a caixa
que o prende, e as cópias dos construtores ficam sem a proteção da pasta `.delta-11`): até a próxima versão, prefira o
Mac. No Windows o v7 ainda não roda: o instalador recusa e você segue no v6.4.1. Abra a pasta do produto no Claude Code e converse com o ATLAS. Na conversa da Luz (o Dia 1), ele
vê junto com você: o print que você cola ou arrasta, os arquivos que você solta em `referencias/`, uma pesquisa na
internet, e, com o navegador ligado (`/chrome`, ou `@browser` no VS Code), os sites que você quiser mostrar. Ele também
monta telas de mentira para você escolher vendo. O v7 se atualiza com
`bash novo-produto-v7.sh --atualizar <pasta>` (não pelo `sincronizar.sh`). Para passar um projeto do v6 para o v7:
`bash novo-produto-v7.sh --passar-do-v6 <pasta> --ensaio` mostra o que seria feito, sem mudar nada. O manual do v7 é
`v7/03-motor/LEIA-ME.md`.

### Como testar

```bash
HOME="$(mktemp -d)" bash .delta-11/tests/rodar-todos.sh                       # a suíte do v6
python3 -B v7/02-regras/ferramentas/conferir-regras.py                          # as regras do v7
python3 -B v7/03-motor/ferramentas/testar-trava.py                              # a trava do v7
```

Os casos novos estão em `.delta-11/tests/scripts/sincronizar.test.sh` e `monitor-delta11-fase-7.test.sh`.

## A 6.4.1 e as versões anteriores

A história da 6.4.1 e das versões anteriores está no ramo `v6`, no arquivo `.delta-11/CHANGELOG.md`.
