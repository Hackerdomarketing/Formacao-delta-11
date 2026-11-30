import { defineConfig } from "@playwright/test";

// A porta vem da esteira (PORTA_DAS_CAPTURAS, uma livre a cada rodada) e o servidor é sempre um novo, desta pasta:
// nunca um que já roda neste computador, de outro produto ou de outra versão.
const porta = Number(process.env.PORTA_DAS_CAPTURAS ?? 4173);

export default defineConfig({
  testDir: "tests",
  testMatch: "*.spec.ts",
  webServer: {
    command: `npm run abrir -- --port ${porta} --strictPort`,
    url: `http://localhost:${porta}`,
    reuseExistingServer: false,
    // Os dados de exemplo (nunca um segredo real): o produto os mostra quando a variável está ligada.
    env: { VITE_DADOS_DE_EXEMPLO: "1", DADOS_DE_EXEMPLO: "1" },
  },
  use: { baseURL: `http://localhost:${porta}` },
});
