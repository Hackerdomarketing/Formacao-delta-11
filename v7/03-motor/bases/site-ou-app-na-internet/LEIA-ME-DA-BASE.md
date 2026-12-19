# Base pronta: site ou app na internet

A "casa que já fica de pé" de todo produto do tipo `site-ou-app-na-internet` do cardápio (decisão de 2026-11-28).
Na Camada 1, cada direção que o dono vê é uma cópia desta base, com as telas já feitas (modelo da Experiência, "As direções").
Na Camada 2 do produto, o CRONOS manda o BACK entregar a base pela esteira, como a primeira entrada (o firmamento): o BACK copia para a raiz do produto a direção que o dono escolheu (a pasta que o item 11 da Luz cita, em `.delta-11/luz/amostras/<direção>/`), tudo menos `node_modules/`, `dist/` e este arquivo; produto sem direção escolhida copia desta pasta. Produto que já existe não recebe esta base de novo: da direção escolhida (uma cópia do código dele), entram pela esteira só os arquivos que mudaram. Ele entrega cada arquivo pelo território dele (tabela abaixo), e o Inspetor revisa a entrada inteira: é a revisão das telas aprovadas antes de começar. Depois, cada camada constrói por cima, sem refazer tela.

| Caminho | O que é | Território |
|---|---|---|
| `package.json`, `biome.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `esteira-comandos.txt`, `.gitignore` | montar, abrir e conferir o produto | back |
| `src/main.tsx`, `src/app/` | a entrada e o esqueleto das telas | front |
| `src/features/` | as partes do negócio (uma pasta por parte) | front |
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
| `tests/capturas.spec.ts`, `tests/telas.json` | o teste das telas: clica o fluxo, tira as fotos e conta os cliques de cada tarefa | shield |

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
- **Biome (`npm run padronizar`):** toda pasta de código do produto, inclusive `supabase/functions/`. Só ficam de fora `node_modules/`, `dist/`, `test-results/`, `playwright-report/`, `coverage/`, `.delta-11/`, `.claude/`, `.codex/` e `referencias/`.
- **TypeScript (`npm run conferir-tipos`, `tsconfig.json`):** `src/` e `tests/` (sem os `*.spec.ts` e o `playwright.config.ts`). O código de `supabase/functions/` é feito para outro ambiente (o Deno) e fica de fora de propósito: ele tem o conferidor de tipos dele, na linha `conferir-tipos:` de `esteira-comandos.txt`.
- **Vitest (`npm run testar`):** os `tests/**/*.test.ts` e `tests/**/*.test.tsx`. **Playwright:** os `tests/**/*.spec.ts`, à parte.

Pasta nova de código (por exemplo, a de uma parte do negócio que não mora em `src/`): o BACK a acrescenta a esta lista, no conferidor que a cobre, e confere que `npm run padronizar` passa nela. Os testes têm tempos-limite folgados (`playwright.config.ts` e `vite.config.ts`) porque a máquina roda vários agentes ao mesmo tempo; não os aperte.

## O teste das telas (`capturas: npm run capturas`)
A linha `capturas:` de `esteira-comandos.txt` roda, na cópia limpa da esteira, `npm run capturas`: instala o navegador de teste (o Chromium do Playwright; a segunda vez só confere) e roda `tests/capturas.spec.ts`. É um comando só, sem `&&` na linha da esteira, e roda igual no Mac e no PowerShell do Windows. A esteira dá uma porta livre a cada rodada (`PORTA_DAS_CAPTURAS`) e o `playwright.config.ts` sobe sempre um servidor novo desta pasta (`reuseExistingServer: false`); depois, ela guarda as fotos e os cliques em `.delta-11/esteira/capturas/`, com a versão do código.
`tests/telas.json` é a cópia que o teste usa da Experiência (`.delta-11/experiencia/`): as telas do fluxo (nome, endereço, estados e os textos da direção escolhida que têm de continuar aparecendo), as ligações de `fluxo.md` e as tarefas de `tarefas.md`. A conferência do Delta-11 confere que os dois dizem o mesmo. Cada tela no código leva `data-tela="<nome>"` e marca a ação principal com `data-acao-principal`.
**Produto com login ou com dados:** o teste nunca usa segredo real. Os dados de exemplo aparecem quando a variável `VITE_DADOS_DE_EXEMPLO` vale `1` (o `playwright.config.ts` a liga no servidor das fotos); o usuário de teste vem desses dados e entra pelo campo `entrar` de `tests/telas.json`: `{"endereco": "/entrar", "campos": {"E-mail": "teste@exemplo.com", "Senha": "senha-de-teste"}, "botao": "Entrar"}` (os rótulos dos campos e o texto do botão como aparecem na tela).
**As contas de teste (todo produto com login):** `teste@exemplo.com` é a conta de quem usa. O VAULT escreve `docs/contas-de-teste.md` com uma conta por papel (quem administra, quem usa, quem não tem acesso, quando houver papéis, e uma conta vazia), todas com e-mail `@exemplo.com` e nenhuma senha escrita. O programa de dados de teste pode rodar duas vezes sem duplicar e se recusa a rodar fora do ambiente local ou de teste. As senhas são sorteadas e ficam no `.env`; o `.env.example` traz só os nomes.
