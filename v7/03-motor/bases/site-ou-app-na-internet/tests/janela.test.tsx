import { afterEach, describe, expect, it, vi } from "vitest";
import { Janela } from "../src/components/Janela";
import { clicar, montarNaTela } from "./ajuda/montar-na-tela";

describe("janela", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("fechada: nada aparece", () => {
    montarNaTela(<Janela aberta={false} aoMudarAberta={() => {}} titulo="Apagar o contato?" />);
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("aberta: tem título, descrição e rodapé, e o botão Fechar pede para fechar", () => {
    const aoMudarAberta = vi.fn();
    montarNaTela(
      <Janela
        aberta
        aoMudarAberta={aoMudarAberta}
        titulo="Apagar o contato?"
        descricao="Ele sai da lista na hora."
        rodape={<button type="button">Apagar</button>}
      />,
    );
    const janela = document.querySelector('[role="dialog"]');
    expect(janela?.textContent).toContain("Apagar o contato?");
    expect(janela?.textContent).toContain("Ele sai da lista na hora.");
    clicar(document.querySelector('[aria-label="Fechar"]'));
    expect(aoMudarAberta).toHaveBeenCalledWith(false);
  });
});
