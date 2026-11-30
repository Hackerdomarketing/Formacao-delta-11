import { afterEach, describe, expect, it } from "vitest";
import { Vazio } from "../src/components/Vazio";
import { montarNaTela } from "./ajuda/montar-na-tela";

describe("vazio", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("diz o que é o lugar e mostra o primeiro passo", () => {
    const tela = montarNaTela(
      <Vazio
        titulo="Nenhum contato ainda"
        explicacao="Os seus contatos aparecem aqui."
        primeiroPasso={<button type="button">Criar o primeiro contato</button>}
      />,
    );
    expect(tela.lugar.textContent).toContain("Nenhum contato ainda");
    expect(tela.lugar.textContent).toContain("Os seus contatos aparecem aqui.");
    expect(tela.lugar.querySelector("button")?.textContent).toBe("Criar o primeiro contato");
  });
});
