import { afterEach, describe, expect, it, vi } from "vitest";
import { MenuDeAcoes } from "../src/components/MenuDeAcoes";
import { clicar, montarNaTela } from "./ajuda/montar-na-tela";

describe("menu de ações", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it('fechado: só o botão "…", com nome para o leitor de tela', () => {
    montarNaTela(<MenuDeAcoes acoes={[{ rotulo: "Duplicar", aoEscolher: () => {} }]} />);
    expect(document.querySelector('[aria-label="Mais ações"]')).not.toBeNull();
    expect(document.querySelector('[role="menuitem"]')).toBeNull();
  });

  it("aberto: mostra as ações, a desligada não age e a escolhida age", () => {
    const duplicar = vi.fn();
    const apagar = vi.fn();
    montarNaTela(
      <MenuDeAcoes
        aberto
        acoes={[
          { rotulo: "Duplicar", aoEscolher: duplicar },
          { rotulo: "Apagar", aoEscolher: apagar, perigo: true, desligada: true },
        ]}
      />,
    );
    const itens = [...document.querySelectorAll('[role="menuitem"]')];
    expect(itens.map((item) => item.textContent)).toEqual(["Duplicar", "Apagar"]);
    expect(itens[1]?.hasAttribute("data-disabled")).toBe(true);
    clicar(itens[1] ?? null);
    expect(apagar).not.toHaveBeenCalled();
    clicar(itens[0] ?? null);
    expect(duplicar).toHaveBeenCalledTimes(1);
  });
});
