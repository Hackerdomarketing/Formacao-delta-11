// Diz se o produto está rodando com os dados de exemplo ligados. Só o teste das fotos liga (o playwright.config.ts põe
// VITE_DADOS_DE_EXEMPLO e DADOS_DE_EXEMPLO em "1"): com eles ligados, toda tela aparece, também a de funcionalidade
// simulada. Na versão publicada ficam desligados, e funcionalidade simulada não aparece.
export function dadosDeExemploLigados(): boolean {
  const noNavegador = import.meta.env?.VITE_DADOS_DE_EXEMPLO === "1";
  const ambiente = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env;
  return noNavegador || ambiente?.DADOS_DE_EXEMPLO === "1";
}
