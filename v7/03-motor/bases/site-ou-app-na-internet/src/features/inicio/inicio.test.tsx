import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { montarNaTela } from "../../../tests/ajuda/montar-na-tela";
import { Rotas } from "../../app/App";
import { TelaDeInicio } from "./telas";

describe("tela de início", () => {
  let desmontar = () => {};
  afterEach(() => desmontar());

  it("mostra o nome do produto e a ação principal", () => {
    const tela = montarNaTela(<TelaDeInicio />);
    desmontar = tela.desmontar;
    expect(tela.lugar.querySelector('[data-tela="inicio"]')).not.toBeNull();
    expect(tela.lugar.querySelector("[data-acao-principal]")?.textContent).toContain("Começar");
  });

  it("de ponta a ponta: quem abre o endereço do produto chega à tela de início", () => {
    const tela = montarNaTela(
      <MemoryRouter initialEntries={["/"]}>
        <Rotas />
      </MemoryRouter>,
    );
    desmontar = tela.desmontar;
    expect(tela.lugar.querySelector('[data-tela="inicio"]')).not.toBeNull();
  });
});
