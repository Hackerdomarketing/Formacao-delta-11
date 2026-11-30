import { afterEach, describe, expect, it } from "vitest";
import { Dica } from "../src/components/Dica";
import { montarNaTela } from "./ajuda/montar-na-tela";

describe("dica", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("escondida: só o que ela explica aparece", () => {
    montarNaTela(
      <Dica texto="Volta ao estado anterior">
        <button type="button">Desfazer</button>
      </Dica>,
    );
    expect(document.body.textContent).not.toContain("Volta ao estado anterior");
  });

  it("aberta: o texto aparece e fica ligado ao que ela explica", () => {
    montarNaTela(
      <Dica texto="Volta ao estado anterior" aberta>
        <button type="button">Desfazer</button>
      </Dica>,
    );
    expect(document.body.textContent).toContain("Volta ao estado anterior");
    expect(document.querySelector('[role="tooltip"]')).not.toBeNull();
  });
});
