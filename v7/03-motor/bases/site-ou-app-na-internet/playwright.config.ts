import { defineConfig } from "@playwright/test";

// A porta vem da esteira (PORTA_DAS_CAPTURAS, uma livre a cada rodada) e o servidor é sempre um novo, desta pasta:
// nunca um que já roda neste computador, de outro produto ou de outra versão.
const porta = Number(process.env.PORTA_DAS_CAPTURAS ?? 4173);

export default defineConfig({
  testDir: "tests",
  testMatch: "*.spec.ts",
  // Tempos folgados de propósito: o Delta-11 põe vários agentes e montagens na mesma máquina, e ela fica lenta de vez em quando.
  // Um teste que só passa com o computador vazio é um teste instável; o prazo largo não muda o que o teste confere.
  timeout: 60_000,
  expect: { timeout: 15_000 },
  // Poucos testes ao mesmo tempo, para não disputar a máquina cheia com os outros agentes.
  workers: 2,
  webServer: {
    command: `npm run abrir -- --port ${porta} --strictPort`,
    url: `http://localhost:${porta}`,
    reuseExistingServer: false,
    // O primeiro servidor da rodada pode demorar a subir com a máquina ocupada.
    timeout: 120_000,
    // Os dados de exemplo (nunca um segredo real): o produto os mostra quando a variável está ligada.
    env: { VITE_DADOS_DE_EXEMPLO: "1", DADOS_DE_EXEMPLO: "1" },
  },
  use: { baseURL: `http://localhost:${porta}`, actionTimeout: 15_000, navigationTimeout: 30_000 },
});
