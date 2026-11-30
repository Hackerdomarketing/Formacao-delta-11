import { afterEach, describe, expect, it, vi } from "vitest";
import { Segmentado } from "../src/components/Segmentado";
import { botaoPeloTexto, clicar, montarNaTela } from "./ajuda/montar-na-tela";

describe("segmentado", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  const opcoes = [
    { valor: "computador", rotulo: "Computador" },
    { valor: "celular", rotulo: "Celular" },
  ];

  it("marca a opção escolhida e avisa a troca", () => {
    const aoMudar = vi.fn();
    montarNaTela(<Segmentado opcoes={opcoes} valor="computador" aoMudar={aoMudar} rotulo="Ver como" />);
    expect(botaoPeloTexto("Computador")?.getAttribute("data-state")).toBe("on");
    expect(botaoPeloTexto("Celular")?.getAttribute("data-state")).toBe("off");
    clicar(botaoPeloTexto("Celular"));
    expect(aoMudar).toHaveBeenCalledWith("celular");
  });

  it("clicar de novo na escolhida não deixa nenhuma opção vazia", () => {
    const aoMudar = vi.fn();
    montarNaTela(<Segmentado opcoes={opcoes} valor="computador" aoMudar={aoMudar} rotulo="Ver como" />);
    clicar(botaoPeloTexto("Computador"));
    expect(aoMudar).not.toHaveBeenCalled();
  });
});
