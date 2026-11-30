import { afterEach, describe, expect, it } from "vitest";
import { Moldura } from "../src/app/Moldura";
import { montarNaTela } from "./ajuda/montar-na-tela";

describe("moldura", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("a trilha mostra onde a pessoa está: os passos de antes são links, o último é a página atual", () => {
    const tela = montarNaTela(
      <Moldura
        trilha={[{ rotulo: "Contatos", endereco: "/contatos" }, { rotulo: "Ana Souza" }]}
        acoes={<button type="button">Publicar</button>}
      >
        <p>O conteúdo</p>
      </Moldura>,
    );
    const link = tela.lugar.querySelector("nav a");
    expect(link?.getAttribute("href")).toBe("/contatos");
    expect(tela.lugar.querySelector('[aria-current="page"]')?.textContent).toBe("Ana Souza");
    expect(tela.lugar.querySelector("header button")?.textContent).toBe("Publicar");
    expect(tela.lugar.querySelector("main")?.textContent).toBe("O conteúdo");
  });
});
