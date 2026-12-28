# Guia dos tipos de software

Preferir sempre o que o dono já tem (a Luz lista) e o plano sem custo que aguente o produto rodando sozinho. Os exemplos são exemplos: vale o que o dono tiver. Regras de lojas e planos mudam: confira na hora de escolher.

| Tipo | Onde roda | Ambiente do dono (momento 2) | Como volta atrás | Alarme e sinal de vida | Custo provável |
|---|---|---|---|---|---|
| Site ou aplicativo na internet | Serviço de hospedagem (por exemplo Cloudflare ou Netlify); dados num serviço de banco (por exemplo Supabase) | Um endereço de prévia, com dados de teste separados dos reais e acesso fechado ao dono | Publicar de novo a última versão boa, na hora | Relato de erros do serviço; verificador de fora que acessa o produto e o banco de tempos em tempos | Nenhum, nos planos de entrada |
| Extensão de navegador | No navegador de quem usa | A extensão instalada só no navegador do dono | Pelo botão de voltar à versão anterior do painel da loja, quando a loja oferece; senão, versão nova revisada pela loja; e uma chave remota desliga a parte quebrada sem nova versão | A extensão envia os próprios erros a um serviço de relato de erros | Conta de desenvolvedor da loja (taxa única) |
| App de celular | No aparelho de quem usa | Distribuição de teste da loja, só para o dono | Versão nova revisada pela loja e chave remota | Relato de falhas do próprio app | Contas de desenvolvedor das lojas (a de uma delas é anual). Conta pessoal nova numa das lojas pode exigir, antes de publicar, um teste fechado com várias pessoas reais por dias seguidos: os testadores (nomes e e-mails) são conteúdo que só o dono dá, pedido na conversa da Luz |
| Programa de computador | Na máquina de quem usa | Instalado na máquina do dono pela esteira | Versão nova; atualização automática quando houver | Relato de erros num arquivo na máquina (só para o dono, não é serviço de fora) ou enviado pelo programa | Só ao ir a público: assinatura do programa, para o sistema não bloquear a instalação; do dono antes: espaço livre, as ferramentas de montar (num Mac, o Xcode) e as permissões de Acessibilidade e de Automação para a tela do app |
| Automação ou robô | Serviço que fica ligado ou roda por agenda (por exemplo funções agendadas na Cloudflare, ou a agenda do repositório) | Uma cópia que roda só com os dados de teste do dono | Igual ao site | Verificador de batimento de outro serviço, que avisa quando uma execução falha ou deixa de acontecer | Igual ao site |
| Interface para outros sistemas | Serviço de funções na internet | Um endereço de prévia | Igual ao site | Verificador de fora e relato de erros | Igual ao site |

**Segurança de cada tipo** (`.delta-11/motor/modelos/seguranca-por-camada.md`): o mapa de ameaças, o ataque e a leitura seguem a linha do tipo. Tipo fora da tabela: o CRONOS manda um PESQUISADOR buscar a referência, pelo caminho da pesquisa de peças. Na Camada 2, o que o tipo pede vai às regras do produto. Cuidado que não vale para o produto: "não se aplica", com o motivo. Dinheiro vale para todo tipo que cobra.

| Tipo | Por onde se entra, ou o que se cuida | Referência |
|---|---|---|
| Site ou aplicativo na internet | Entradas pela rede | OWASP ASVS (Application Security Verification Standard) |
| Interface para outros sistemas | Quem pode chamar o quê; a falha número um é o controle de acesso no nível do objeto quebrado (broken object level authorization) | OWASP API Security Top 10 |
| Aplicativo de celular | Dados guardados no aparelho, criptografia, autenticação, rede, permissões do sistema, atualização | OWASP MASVS (Mobile Application Security Verification Standard) |
| Extensão de navegador | Pedir o mínimo de permissões; tratar como hostil tudo o que vem da página | — |
| Programa de computador | Arquivos, permissões do sistema, atualização do programa; com conta, o login (ficha `login-e-sessao`) | — |
| Automação ou robô | Credenciais, gatilhos, entradas | — |

**Tipos com tela** (site ou aplicativo, programa de computador): a cara do produto entra na Luz, e a Experiência, na Camada 2.

**Uma pasta por funcionalidade (todo tipo de software):** cada funcionalidade mora numa pasta só dela, no endereço das regras do produto (a base pronta já o traz), com o código, os testes e o `manifesto-da-funcionalidade.json`, só dados: `nome`, `implementacao` (`simulada` ou `real`), `chave`, `telas` (vazia no que não tem tela), `ligacoes` e `tarefas`. Funcionalidade nova não edita arquivo comum. A simulada fica fora da versão publicada: um teste com a marca `simuladas-fora-da-versao-publicada` o prova. A `chave` é `null` ou a chave de funcionalidade (`nome, responsavel, retirar_ate`): nasce desligada, a tela pergunta a um lugar só e o teste roda nas duas posições; o dono a muda sem publicar onde há servidor; sem servidor, no arquivo de configuração do produto; por pessoa ou grupo, só com login. Ela esconde a tela; o que o servidor entrega, o servidor protege. A conferência reprova o manifesto incompleto e o `tests/telas.json` diferente dos manifestos.

**Login e loja:** todo produto com login tem as contas de teste (`consulta-vault.md`); app de celular e extensão que vão a uma loja levam também a conta do revisor, porque a loja recusa o envio em que o revisor não consegue entrar.

**A esteira** é o programa do motor, instalado no repositório (o produto escreve só os comandos dela): roda a cada entrega, aqui, para a mudança entrar, e a cada envio, na automação do repositório (por exemplo GitHub Actions), que confere de novo sem depender deste computador; com ela ligada, a publicação espera a aprovação dela. Ela roda numa máquina de cada sistema para o qual o produto é feito, a linha `sistemas:` dos comandos da esteira (sem ela, a esteira recusa tudo); sem o GitHub, a publicação espera, a não ser que o dono insista. O navegador de teste roda pela biblioteca de testes (por exemplo o Playwright): chamado direto, pela caixa, ele fica sem a sessão de tela e não abre.

| Tipo | `sistemas:` | Quem decide |
|---|---|---|
| Site, loja, interface para outros sistemas, serviço na internet | `linux` (o servidor) | o ATLAS |
| App de Mac | `mac` | o ATLAS |
| Programa de computador, ferramenta de terminal ou tipo em dúvida | `mac`, `windows`, `linux`: um ou mais | o dono, perguntado pelo ATLAS |

**Programa de Mac (o app de Mac só existe no Mac):** os comandos da esteira dizem `ambiente:` (onde o app é instalado e guarda os dados), `app:` e `atalho:`; o SwiftPM monta pela caixa com `--disable-sandbox`; a linha `sistemas:` é `mac`; só o Revisor usa a janela, pela tela do app. As regras do produto (Camada 2) copiam daqui os itens abaixo, para os briefs os levarem.
- **A tela, o teclado e os programas são do dono:** nada abre sozinho na tela dele. A publicação instala sem abrir o app (o dono o abre, ou ele liga com o Mac); o fluxo principal, testado pela esteira, prova o caminho inteiro pelo código, sobre uma cópia dos dados numa pasta temporária (nunca os dados do dono), sem janela. Pela caixa do produto, nenhum comando grava nos dados do app (só o publicar da esteira), abre app, liga serviço (`launchctl`), manda ordem a outro programa, simula tecla ou chega à tela: a caixa recusa, e um programa lá dentro não tem sessão de tela. A janela é do Revisor, com a tela do app, na hora que o dono libera (a chamada 2; o ATLAS escreve `.delta-11/tela-liberada.md`); ali o app abre como o dono abre, pelo sistema, nunca o executável direto. Recusada a tela, vale o uso do dono no momento 2.
- **O System Events é negado** (o `osascript` dá erro de privilégio): quem precisa da janela é o Revisor, pela tela do app, nunca `osascript` nem eventos postados por uma prova.
- **"Depois de reiniciar"** se prova sem reiniciar o Mac, uma coisa por vez: o processo morto logo depois de guardar (`kill -9`), a gravação até o disco (`fullfsync`), o lugar dos dados fora das pastas temporárias e o programa começando de novo sobre os mesmos dados (numa cópia de teste, sem janela). O reinício de verdade fica para o uso e para o critério do ligar sozinho.

**Os agentes depois do Dia 7:** o SCOUT roda na automação do repositório (por exemplo a ação do Claude Code), ligado pelo alarme, com a credencial do Claude guardada no cofre do repositório; ela custa (assinatura ou uso pago) e, sem estar combinada na Luz, é algo que só o dono dá. O caminho de um pedido roda onde o dono conversa com o ATLAS.

**Cuidado com planos sem custo que pausam ou desligam sozinhos:** banco gratuito que pausa depois de alguns dias sem uso (o verificador de fora precisa consultá-lo); agenda de um repositório público que se desliga depois de muito tempo sem atividade no repositório (acessar o produto não conta: use agenda de outro serviço, ou o plano não serve para o produto rodar sozinho).

**Todo programa que guarda dados na máquina:** as regras da Camada 2 pedem, numa frase só, que nenhum dado guardado se perca ou mude em silêncio. Como o código trata cada falha (a cópia de segurança com o arquivo em uso, a atualização do app, o processo morto no meio da gravação, a máquina dormindo) é da Camada 3, conferido pelo Inspetor e pelo Destruidor. A regra que protege os dados se prova onde o comando roda (no banco: o autorizador, o gatilho, a permissão), nunca lendo o texto do código.

**A guarda que quebra de novo** (a mesma guarda, quebrada `correcao_repetida_max`): não é rachadura de uma camada de baixo. O CRONOS reabre a própria camada, consulta o ARQUITETO se o desenho de um produto grande precisar mudar e registra na abertura o que as ordens de trabalho devem cobrir:
1. o que sai do código da camada, por o critério dela não pedir, e que a guarda teria de vigiar;
2. a lista de todos os jeitos de a ferramenta fazer o que a guarda proíbe (os comandos, as funções da biblioteca, outros programas, o sistema de arquivos), cada um fechado ou no decidido não fazer: o próximo Destruidor, que carrega a abertura, ataca por ela;
3. onde a guarda fica: onde o comando roda; sobre o código, no que o compilador monta (a lista de fontes do alvo e os símbolos montados), com os testes pelo alvo, nunca por um padrão de pasta;
4. que a publicação leva a mesma montagem que foi testada.

**Software instalado na máquina de quem usa** (extensão, app, programa): a máquina mede o "roda sozinho" pelo relato de erros e pelo serviço de fora que o produto usa; sem nenhum dos dois, não há como medir, e a Luz precisa prever um.
