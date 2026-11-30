import { afterEach, describe, expect, it, vi } from "vitest";
import { Gaveta } from "../src/components/Gaveta";
import { clicar, montarNaTela } from "./ajuda/montar-na-tela";

describe("gaveta", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("fechada: nada aparece", () => {
    montarNaTela(<Gaveta aberta={false} aoMudarAberta={() => {}} titulo="Ajustes" />);
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("aberta: mostra o título e o conteúdo, e fecha pelo botão", () => {
    const aoMudarAberta = vi.fn();
    montarNaTela(
      <Gaveta aberta aoMudarAberta={aoMudarAberta} titulo="Ajustes">
        <p>Cor de fundo</p>
      </Gaveta>,
    );
    const gaveta = document.querySelector('[role="dialog"]');
    expect(gaveta?.textContent).toContain("Ajustes");
    expect(gaveta?.textContent).toContain("Cor de fundo");
    clicar(document.querySelector('[aria-label="Fechar"]'));
    expect(aoMudarAberta).toHaveBeenCalledWith(false);
  });
});
