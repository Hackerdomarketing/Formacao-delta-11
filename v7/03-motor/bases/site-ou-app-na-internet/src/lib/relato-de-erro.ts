// O alarme e o relato de erro (Camada 4 do produto): todo erro que escapa vira um registro claro, com a hora e o endereço da tela.
export type RelatoDeErro = { quando: string; mensagem: string; onde: string };

const relatos: RelatoDeErro[] = [];

export function registrarErro(erro: unknown): RelatoDeErro {
  const relato = {
    quando: new Date().toISOString(),
    mensagem: erro instanceof Error ? erro.message : String(erro),
    onde: typeof location === "undefined" ? "" : location.pathname,
  };
  relatos.push(relato);
  console.error("[relato de erro]", relato);
  return relato;
}

export function relatosDeErro(): readonly RelatoDeErro[] {
  return relatos;
}

export function ligarRelatoDeErro(): void {
  window.addEventListener("error", (evento) => registrarErro(evento.error ?? evento.message));
  window.addEventListener("unhandledrejection", (evento) => registrarErro(evento.reason));
}
