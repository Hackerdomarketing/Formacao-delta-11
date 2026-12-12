/// <reference types="vitest/config" />

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Só os testes do Vitest (*.test.ts e *.test.tsx); o de ponta a ponta (*.spec.ts) é do Playwright, que roda à parte.
  // Tempos folgados de propósito: o Delta-11 põe vários agentes e montagens na mesma máquina, e ela fica lenta de vez em quando.
  // O prazo largo não muda o que o teste confere; só impede que a lentidão da máquina derrube um teste certo.
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.ts", "tests/**/*.test.tsx"],
    testTimeout: 30_000,
    hookTimeout: 30_000,
  },
});
