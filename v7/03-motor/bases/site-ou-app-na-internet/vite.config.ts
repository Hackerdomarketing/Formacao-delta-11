/// <reference types="vitest/config" />

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Todo *.test e *.spec, em qualquer pasta, é do Vitest: o que o `testes:` de esteira-comandos.txt conta tem de ser rodado.
  // Só ficam de fora os dois do Playwright, que têm comando próprio: o das telas (`capturas:`) e o de ponta a ponta (Camada 7).
  // Tempos folgados de propósito: o Delta-11 põe vários agentes e montagens na mesma máquina, e ela fica lenta de vez em quando.
  // O prazo largo não muda o que o teste confere; só impede que a lentidão da máquina derrube um teste certo.
  test: {
    environment: "jsdom",
    include: ["**/*.test.ts", "**/*.test.tsx", "**/*.spec.ts", "**/*.spec.tsx"],
    exclude: ["**/node_modules/**", "**/.*/**", "dist/**", "referencias/**", "copias-de-seguranca/**", "tests/capturas.spec.ts", "tests/ponta-a-ponta.spec.ts"],
    testTimeout: 30_000,
    hookTimeout: 30_000,
  },
});
