// O teste das telas (território do SHIELD): clica o fluxo da Experiência, tira as fotos que provam e conta os cliques de cada tarefa.
// Lê tests/telas.json, a cópia que o teste usa da Experiência (a conferência do Delta-11 a compara com .delta-11/experiencia/):
//   telas:    o nome (o mesmo da marca data-tela na tela), o endereço, os estados e os textos que têm de aparecer (os da direção escolhida);
//   ligacoes: as linhas de fluxo.md ({origem, texto, destino}, ou {origem, texto, fora} para o que sai do produto);
//   tarefas:  as de tarefas.md ({tarefa, de, ate}); o máximo de cliques fica em tarefas.md;
//   entrar:   opcional, quando o produto tem login: {endereco, campos: {"<rótulo do campo>": "<valor>"}, botao}, com o usuário de
//             teste dos dados de exemplo (nunca uma senha real).
// Antes de cada foto, espera a marca data-tela visível e falha se a página deu erro. Salva em test-results/capturas/
// <tela>-computador.png (1280 px) e <tela>-celular.png (390 px), cada estado em <tela>-<estado>-..., e cliques-<n>.json por tarefa;
// a esteira guarda tudo em .delta-11/esteira/capturas/, com a versão do código.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";

type EstadoDaTela = { nome: string; endereco: string };
type Tela = { nome: string; endereco: string; estados?: EstadoDaTela[]; tem_de_aparecer?: string[] };
type Ligacao = { origem: string; texto: string; destino?: string; fora?: string };
type Tarefa = { tarefa: string; de: string; ate: string };
type Entrar = { endereco: string; campos: Record<string, string>; botao: string };

const dados = JSON.parse(readFileSync(new URL("./telas.json", import.meta.url), "utf-8")) as {
  telas: Tela[];
  ligacoes?: Ligacao[];
  tarefas?: Tarefa[];
  entrar?: Entrar;
};
const telas = new Map(dados.telas.map((tela) => [tela.nome, tela]));
const dentro = (dados.ligacoes ?? []).filter((ligacao) => ligacao.destino);
const PASTA = "test-results/capturas";
const TOQUE_MINIMO = 44;
const tamanhos = [
  { onde: "computador", largura: 1280, altura: 800 },
  { onde: "celular", largura: 390, altura: 844 },
];

function vigiarErros(page: Page): string[] {
  const erros: string[] = [];
  page.on("pageerror", (erro) => erros.push(erro.message));
  return erros;
}

async function entrarSePrecisa(page: Page) {
  if (!dados.entrar) return;
  await page.goto(dados.entrar.endereco);
  for (const [rotulo, valor] of Object.entries(dados.entrar.campos)) {
    await page.getByLabel(rotulo, { exact: true }).fill(valor);
  }
  await page.getByRole("button", { name: dados.entrar.botao, exact: true }).click();
  await page.waitForLoadState("networkidle");
}

async function abrir(page: Page, endereco: string, tela: string) {
  await page.goto(endereco);
  await expect(page.locator(`[data-tela="${tela}"]`), `a tela ${tela} não mostrou a marca data-tela`).toBeVisible();
}

function alvo(page: Page, texto: string) {
  return page
    .getByRole("button", { name: texto, exact: true })
    .or(page.getByRole("link", { name: texto, exact: true }))
    .first();
}

for (const tela of dados.telas) {
  const vistas = [{ arquivo: tela.nome, endereco: tela.endereco, principal: true }].concat(
    (tela.estados ?? []).map((estado) => ({
      arquivo: `${tela.nome}-${estado.nome}`,
      endereco: estado.endereco,
      principal: false,
    })),
  );
  for (const vista of vistas) {
    for (const tamanho of tamanhos) {
      test(`foto de ${vista.arquivo} no ${tamanho.onde}`, async ({ page }) => {
        const erros = vigiarErros(page);
        await page.setViewportSize({ width: tamanho.largura, height: tamanho.altura });
        await entrarSePrecisa(page);
        await abrir(page, vista.endereco, tela.nome);
        await page.waitForLoadState("networkidle");
        if (vista.principal && tamanho.onde === "computador") {
          for (const texto of tela.tem_de_aparecer ?? []) {
            await expect(page.getByText(texto).first(), `"${texto}" não aparece na tela ${tela.nome}`).toBeVisible();
          }
          const principal = page.locator("[data-acao-principal]");
          await expect(
            principal.first(),
            `a tela ${tela.nome} não marca a ação principal (data-acao-principal)`,
          ).toBeVisible();
          let alcancou = false;
          for (let tecla = 0; tecla < 40 && !alcancou; tecla++) {
            await page.keyboard.press("Tab");
            alcancou = await page.evaluate(() => Boolean(document.activeElement?.closest("[data-acao-principal]")));
          }
          expect(alcancou, `a ação principal da tela ${tela.nome} não se alcança pela tecla Tab`).toBe(true);
        }
        if (tamanho.onde === "celular") {
          const pequenos = await page.evaluate((minimo) => {
            const seletor = 'button, [role="button"], a[href], input:not([type="hidden"]), select, textarea, summary';
            return [...document.querySelectorAll<HTMLElement>(seletor)]
              .filter((elemento) => elemento.offsetParent !== null && !elemento.closest("p"))
              .map((elemento) => {
                const marcavel = elemento instanceof HTMLInputElement && ["checkbox", "radio"].includes(elemento.type);
                const caixa = (marcavel && elemento.closest("label")) || elemento;
                const { width, height } = caixa.getBoundingClientRect();
                return {
                  nome: (elemento.textContent || elemento.getAttribute("aria-label") || elemento.tagName)
                    .trim()
                    .slice(0, 40),
                  width,
                  height,
                };
              })
              .filter(({ width, height }) => width < minimo || height < minimo)
              .map(({ nome, width, height }) => `${nome} (${Math.round(width)}x${Math.round(height)})`);
          }, TOQUE_MINIMO);
          expect(pequenos, `alvos de toque menores que ${TOQUE_MINIMO}px no celular, na tela ${tela.nome}`).toEqual([]);
        }
        expect(erros, `a página deu erro na tela ${tela.nome}`).toEqual([]);
        await page.screenshot({ path: `${PASTA}/${vista.arquivo}-${tamanho.onde}.png`, fullPage: true });
      });
    }
  }
}

for (const ligacao of dados.ligacoes ?? []) {
  const destino = ligacao.destino ?? `fora: ${ligacao.fora}`;
  test(`clique: ${ligacao.origem} — "${ligacao.texto}" → ${destino}`, async ({ page }) => {
    const origem = telas.get(ligacao.origem);
    expect(origem, `a tela ${ligacao.origem} não está em telas`).toBeTruthy();
    const erros = vigiarErros(page);
    await entrarSePrecisa(page);
    await abrir(page, origem?.endereco ?? "/", ligacao.origem);
    if (!ligacao.destino) {
      await expect(alvo(page, ligacao.texto), `"${ligacao.texto}" não está na tela ${ligacao.origem}`).toBeVisible();
      return;
    }
    await alvo(page, ligacao.texto).click();
    await expect(
      page.locator(`[data-tela="${ligacao.destino}"]`),
      `"${ligacao.texto}" não leva à tela ${ligacao.destino}`,
    ).toBeVisible();
    expect(erros, "a página deu erro no clique").toEqual([]);
  });
}

function caminho(de: string, ate: string): Ligacao[] | undefined {
  const fila: { tela: string; passos: Ligacao[] }[] = [{ tela: de, passos: [] }];
  const vistas = new Set([de]);
  while (fila.length) {
    const atual = fila.shift() as { tela: string; passos: Ligacao[] };
    if (atual.tela === ate) return atual.passos;
    for (const ligacao of dentro.filter((l) => l.origem === atual.tela && !vistas.has(l.destino as string))) {
      vistas.add(ligacao.destino as string);
      fila.push({ tela: ligacao.destino as string, passos: [...atual.passos, ligacao] });
    }
  }
  return undefined;
}

(dados.tarefas ?? []).forEach((tarefa, indice) => {
  test(`tarefa: ${tarefa.tarefa}`, async ({ page }) => {
    const passos = caminho(tarefa.de, tarefa.ate);
    expect(passos, `nenhum caminho de cliques de ${tarefa.de} até ${tarefa.ate} no fluxo`).toBeTruthy();
    const erros = vigiarErros(page);
    await entrarSePrecisa(page);
    await abrir(page, telas.get(tarefa.de)?.endereco ?? "/", tarefa.de);
    let cliques = 0;
    for (const passo of passos ?? []) {
      await alvo(page, passo.texto).click();
      cliques++;
      await expect(
        page.locator(`[data-tela="${passo.destino}"]`),
        `"${passo.texto}" não leva à tela ${passo.destino}`,
      ).toBeVisible();
    }
    expect(erros, "a página deu erro na tarefa").toEqual([]);
    mkdirSync(PASTA, { recursive: true });
    writeFileSync(
      `${PASTA}/cliques-${indice + 1}.json`,
      JSON.stringify({ tarefa: tarefa.tarefa, de: tarefa.de, ate: tarefa.ate, cliques }),
    );
  });
});
