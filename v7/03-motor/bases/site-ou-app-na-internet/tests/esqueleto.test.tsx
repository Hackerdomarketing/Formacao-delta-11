import { afterEach, describe, expect, it } from "vitest";
import { Esqueleto } from "../src/components/Esqueleto";
import { montarNaTela } from "./ajuda/montar-na-tela";

describe("esqueleto", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("guarda o espaço pedido e o leitor de tela o pula", () => {
    const tela = montarNaTela(<Esqueleto className="h-24 w-full" />);
    const esqueleto = tela.lugar.querySelector("[data-esqueleto]");
    expect(esqueleto?.getAttribute("aria-hidden")).toBe("true");
    expect(esqueleto?.className).toContain("h-24");
  });
});
