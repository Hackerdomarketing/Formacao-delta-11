// Ajuda dos testes das peças: monta uma peça numa página de mentira (jsdom) e devolve como trocá-la e desmontá-la.
import { act, type ReactNode } from "react";
import { createRoot } from "react-dom/client";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

// O jsdom não tem o observador de tamanho que as peças flutuantes do Radix usam para se posicionar.
if (!("ResizeObserver" in globalThis)) {
  (globalThis as { ResizeObserver?: unknown }).ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}

export function montarNaTela(peca: ReactNode) {
  const lugar = document.createElement("div");
  document.body.append(lugar);
  const raiz = createRoot(lugar);
  act(() => raiz.render(peca));
  return {
    lugar,
    trocar(nova: ReactNode) {
      act(() => raiz.render(nova));
    },
    desmontar() {
      act(() => raiz.unmount());
      lugar.remove();
    },
  };
}

export function clicar(elemento: Element | null) {
  if (!elemento) throw new Error("O elemento para clicar não está na tela.");
  act(() => {
    elemento.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
    elemento.dispatchEvent(new MouseEvent("mouseup", { bubbles: true, button: 0 }));
    elemento.dispatchEvent(new MouseEvent("click", { bubbles: true, button: 0 }));
  });
}

export function botaoPeloTexto(texto: string): HTMLButtonElement | null {
  return [...document.querySelectorAll("button")].find((botao) => botao.textContent?.trim() === texto) ?? null;
}
