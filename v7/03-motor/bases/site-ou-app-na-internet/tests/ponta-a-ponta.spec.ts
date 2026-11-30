// O teste de ponta a ponta (Camada 7 do produto): usa o produto como a pessoa usa, do começo ao resultado principal da Luz.
// Roda com o @playwright/test (já no package.json da base): na Camada 7, o BACK põe em esteira-comandos.txt
// a linha `fluxo-principal: npx playwright test tests/ponta-a-ponta.spec.ts`. O SHIELD troca o passo de exemplo pelo caminho que a Luz promete.
import { expect, test } from "@playwright/test";

test("a pessoa abre o produto e chega ao resultado principal", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});
