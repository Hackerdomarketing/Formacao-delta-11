# Base pronta: site ou app na internet

A "casa que já fica de pé" de todo produto do tipo `site-ou-app-na-internet` do cardápio (decisão de 2026-11-28).
Na Camada 1, cada direção que o dono vê é uma cópia desta base, com as telas já feitas (modelo da Experiência, "As direções").
Na Camada 2 do produto, o CRONOS manda o BACK entregar a base pela esteira, como a primeira entrada (o firmamento): o BACK copia para a raiz do produto a direção que o dono escolheu (a pasta que o item 11 da Luz cita, em `.delta-11/luz/amostras/<direção>/`), tudo menos `node_modules/`, `dist/` e este arquivo; produto sem direção escolhida copia desta pasta. Produto que já existe não recebe esta base de novo: da direção escolhida (uma cópia do código dele), entram pela esteira só os arquivos que mudaram. Ele entrega cada arquivo pelo território dele (tabela abaixo), e o Inspetor revisa a entrada inteira: é a revisão das telas aprovadas antes de começar. Depois, cada camada constrói por cima, sem refazer tela.

| Caminho | O que é | Território |
|---|---|---|
| `package.json`, `biome.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `esteira-comandos.txt`, `.gitignore` | montar, abrir e conferir o produto | back |
| `src/main.tsx`, `src/app/` | a entrada, as rotas (montadas pelos manifestos das funcionalidades) e a tela de endereço não encontrado | front |
| `src/features/<nome>/` | uma funcionalidade por pasta: o manifesto, as telas e a lógica dela | front; os testes dela (`*.test.tsx`), shield |
| `src/chaves/` | as chaves de funcionalidade (liga e desliga) | back |
| `src/lib/dados-de-exemplo.ts` | a leitura da marca dos dados de exemplo | back |
| `src/components/` | as peças comuns, com os estados | front |
| `src/app/estilo.css` | a aparência (Tailwind) | pixel |
| `src/aparencia/` | o sistema visual | pixel |
| `src/lib/relato-de-erro.ts` | o alarme e o relato de erro (Camada 4) | engine |
| `scripts/copia-de-seguranca.mjs`, `scripts/recuperar-copia.mjs` | a cópia de segurança e a recuperação dela (repõe e confere arquivo por arquivo) (Camada 7) | vault |
| `scripts/marcar-versao.mjs` | a marca de versão (Camada 7) | back |
| `tests/`, `playwright.config.ts` | os testes, o de ponta a ponta incluído (Camada 7) e o das telas; o `@playwright/test` já vem no `package.json` | shield |
| `docs/` | a documentação para quem nunca viu e o roteiro de operação (Camada 7) | documentador escreve pelo ATLAS; o BACK entrega |
| `docs/ferramentas-e-contas.md` | a lista das ferramentas e contas do dono: cada serviço, conta e gasto de fora | back |
| `public/` | imagens e arquivos públicos | pixel |
| `tests/capturas.spec.ts`, `tests/telas.json`, `scripts/gerar-telas.mjs` | o teste das telas: clica o fluxo, tira as fotos e conta os cliques de cada tarefa; o `tests/telas.json` é gerado dos manifestos | shield |
| `tests/funcionalidades.test.tsx` | a prova de quem vê o quê: funcionalidade simulada fora da versão publicada e cada chave nas duas posições | shield |

As peças são as da base do cardápio, nas versões exatas dele; as de `quando_precisar` entram só quando a Luz pede.

## Todo o visual pelas peças
Definidas as bibliotecas, principalmente as de design, todas as partes do produto usam essas bibliotecas. As peças prontas de `src/components/`:
- **Ação e aviso:** `Botao`, `Pilula`, `Dica`, `AvisoFlutuante`, `MenuDeAcoes`, `Janela`, `Gaveta`, `Abas`, `Segmentado`, `Icone`.
- **Formulário:** `Campo` (texto), `Selecao` (escolher numa lista), `CaixaDeMarcar` (sim ou não), `EscolhaUnica` (uma entre poucas, à vista), `Data` (calendário), `Arquivo` (enviar arquivo, com arrastar e soltar).
- **Estados e espaço:** `Carga`, `Esqueleto`, `Vazio`, `AreaDeRolagem`. A barra de rolagem da página inteira já sai nas cores do tema (`src/aparencia/tema.css`).

Nunca a peça crua do navegador: `<select>`, `<input type="checkbox|radio|date|time|range|color">`, `<dialog>`, `<datalist>`, o campo de arquivo à vista, nem `alert`, `confirm` e `prompt`; escritas na marcação ou criadas por função (`h('select')`, `createElement('input')` com o `type` depois). O campo de arquivo que a peça aciona fica escondido com `hidden`, `sr-only` ou `display: none` (o `aria-hidden` não o esconde). Elas aparecem com o desenho do sistema e destoam da tela. A conferência de cada camada as acha e aponta o arquivo e a linha. Peça que falta: o FRONT a monta com a biblioteca escolhida, em `src/components/`, no estilo do produto.
Estrutura: React com Vite, organizada como um projeto profissional.
O padronizador é o Biome (`biome.json`); ele passou no teste de 28/11 (arruma o código sem mudar o que ele faz e não briga com o TypeScript).

## Quem confere cada pasta de código
- **Biome (`npm run padronizar`):** toda pasta de código do produto, inclusive `supabase/functions/`. Só ficam de fora `node_modules/`, `dist/`, `test-results/`, `playwright-report/`, `coverage/`, `.delta-11/`, `.claude/`, `.codex/`, `referencias/` e o `tests/telas.json` (gerado).
- **TypeScript (`npm run conferir-tipos`, `tsconfig.json`):** `src/` e `tests/` (sem os `*.spec.ts` e o `playwright.config.ts`). O código de `supabase/functions/` é feito para outro ambiente (o Deno) e fica de fora de propósito: ele tem o conferidor de tipos dele, na linha `conferir-tipos:` de `esteira-comandos.txt`.
- **Vitest (`npm run testar`):** todo `*.test.ts(x)` e `*.spec.ts(x)`, em qualquer pasta (os de cada funcionalidade moram na pasta dela); antes, gera de novo o `tests/telas.json` dos manifestos (só grava se mudou); `npm run conferir-telas` só confere, sem gravar. **Playwright:** só `tests/capturas.spec.ts` (linha `capturas:`) e `tests/ponta-a-ponta.spec.ts` (linha `fluxo-principal:`, que entra na Camada 7). Outro arquivo que importe o `@playwright/test` cai no Vitest e reprova: nenhum comando o rodaria.

Pasta nova de código (por exemplo, a de uma parte do negócio que não mora em `src/`): o BACK a acrescenta a esta lista, no conferidor que a cobre, e confere que `npm run padronizar` passa nela. Os testes têm tempos-limite folgados (`playwright.config.ts` e `vite.config.ts`) porque a máquina roda vários agentes ao mesmo tempo; não os aperte.

## As funcionalidades (`src/features/<nome>/`)
Cada funcionalidade mora numa pasta própria: o manifesto (`manifesto-da-funcionalidade.json`, só dados), as telas (`telas.tsx`, que exporta `telas`: o nome de cada tela e o componente dela), a lógica e os testes dela. Funcionalidade nova não edita arquivo comum: `src/app/funcionalidades.ts` acha as pastas sozinho e `src/app/App.tsx` monta uma rota por tela. `inicio` é o exemplo.

O manifesto:
- `nome`: o nome da funcionalidade.
- `implementacao`: `"simulada"` (a tela existe, mas o que ela mostra ainda não é feito de verdade) ou `"real"`. Vale para todas as telas dela.
- `chave`: `null` (sem chave) ou `{"nome", "responsavel", "retirar_ate"}`: a chave de funcionalidade, quem responde por ela (pessoa ou papel) e a data (`AAAA-MM-DD`) em que ela sai do código.
- `assuntos_de_seguranca`: lista (vazia quando não toca nenhum) só com `login-ou-permissao`, `dado-pessoal`, `dinheiro`, `envio-de-arquivo`, `chave-ou-segredo` e `dado-de-fora`.
- `telas`: de cada uma, `nome` (o mesmo do `data-tela`), `endereco`, `estados` e `tem_de_aparecer`. Funcionalidade sem tela: lista vazia.
- `ligacoes`, `tarefas` e, no produto com login, `entrar`: os do teste das telas, na funcionalidade a que pertencem.

**Quem vê o quê** (um lugar só decide: `funcionalidadeVisivel`, em `src/app/funcionalidades.ts`): com os dados de exemplo ligados, tudo aparece; desligados (a versão publicada), a funcionalidade simulada não aparece, e a real aparece se não tem chave ou se a chave está ligada. `tests/funcionalidades.test.tsx` prova isso (leva a marca `simuladas-fora-da-versao-publicada`, que a conferência do Delta-11 procura) e testa cada chave nas duas posições.

**As chaves (`src/chaves/`):** a tela nunca decide sozinha; pergunta a `chaveLigada`. Toda chave nasce desligada. Em `chaves.json`, cada chave vale `true` (ligada para todos), `false` ou ausente (desligada), ou `{"grupos": [...], "pessoas": [...]}` (ligada só para esses, no produto com login). Produto sem servidor: mudar a chave pede publicar de novo. Produto com servidor: troque a fonte com `trocarFonteDasChaves`, para o dono mudar a chave sem publicar (no painel de administrador, quando houver). A chave esconde a tela; o que o servidor entrega continua protegido pelo servidor.

**Os dados de exemplo (`src/lib/dados-de-exemplo.ts`):** ligados quando `VITE_DADOS_DE_EXEMPLO` (ou `DADOS_DE_EXEMPLO`, fora do navegador) vale `1`; nunca na versão publicada.

O teste de ponta a ponta de cada uma é um `*.test.tsx` na pasta dela, como o segundo de `src/features/inicio/inicio.test.tsx`: monta `<Rotas />` no endereço da tela, faz o que a pessoa faz e confere o resultado. O `tests/ponta-a-ponta.spec.ts` é o do fluxo do produto inteiro (Camada 7).

**Hospedagem:** as rotas vivem no navegador; quem entrega o site devolve o `index.html` para qualquer endereço.

## O teste das telas (`capturas: npm run capturas`)
A linha `capturas:` de `esteira-comandos.txt` roda, na cópia limpa da esteira, `npm run capturas`: instala o navegador de teste (o Chromium do Playwright; a segunda vez só confere) e roda `tests/capturas.spec.ts`. É um comando só, sem `&&` na linha da esteira, e roda igual no Mac e no PowerShell do Windows. A esteira dá uma porta livre a cada rodada (`PORTA_DAS_CAPTURAS`) e o `playwright.config.ts` sobe sempre um servidor novo desta pasta (`reuseExistingServer: false`); depois, ela guarda as fotos e os cliques em `.delta-11/esteira/capturas/`, com a versão do código.
`tests/telas.json` é gerado dos manifestos das funcionalidades por `npm run gerar-telas` (nunca à mão) e diz o mesmo que a Experiência (`.delta-11/experiencia/`): as telas do fluxo (nome, endereço, estados e os textos da direção escolhida que têm de continuar aparecendo), as ligações de `fluxo.md` e as tarefas de `tarefas.md`. `npm run testar` e `npm run capturas` o geram de novo antes de rodar. Com equipes de funcionalidade abertas, nenhuma equipe o entrega: o SHIELD o gera e entrega uma vez, ao fechar a camada. A conferência do Delta-11 confere que ele bate com os manifestos e com a Experiência. Cada tela no código leva `data-tela="<nome>"` e marca a ação principal com `data-acao-principal`.
**Produto com login ou com dados:** o teste nunca usa segredo real. Os dados de exemplo aparecem quando a variável `VITE_DADOS_DE_EXEMPLO` vale `1` (o `playwright.config.ts` a liga no servidor das fotos); o usuário de teste vem desses dados e entra pelo campo `entrar` de `tests/telas.json`: `{"endereco": "/entrar", "campos": {"E-mail": "teste@exemplo.com", "Senha": "senha-de-teste"}, "botao": "Entrar"}` (os rótulos dos campos e o texto do botão como aparecem na tela).
**As contas de teste (todo produto com login):** `teste@exemplo.com` é a conta de quem usa. O VAULT escreve `docs/contas-de-teste.md` com uma conta por papel (quem administra, quem usa, quem não tem acesso, quando houver papéis, e uma conta vazia), todas com e-mail `@exemplo.com` e nenhuma senha escrita. O programa de dados de teste pode rodar duas vezes sem duplicar e se recusa a rodar fora do ambiente local ou de teste. As senhas são sorteadas e ficam no `.env`; o `.env.example` traz só os nomes.
