import { IconHome } from "@tabler/icons-react";
import { afterEach, describe, expect, it } from "vitest";
import { Icone } from "../src/components/Icone";
import { montarNaTela } from "./ajuda/montar-na-tela";

describe("ícone", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("sem rótulo é enfeite: o leitor de tela o pula", () => {
    const tela = montarNaTela(<Icone icone={IconHome} />);
    const desenho = tela.lugar.querySelector("svg");
    expect(desenho?.getAttribute("aria-hidden")).toBe("true");
    expect(desenho?.getAttribute("width")).toBe("20");
  });

  it("com rótulo é lido, no tamanho pedido", () => {
    const tela = montarNaTela(<Icone icone={IconHome} rotulo="Início" tamanho={24} />);
    const desenho = tela.lugar.querySelector("svg");
    expect(desenho?.getAttribute("aria-label")).toBe("Início");
    expect(desenho?.getAttribute("role")).toBe("img");
    expect(desenho?.getAttribute("width")).toBe("24");
  });
});
