import { afterEach, describe, expect, it } from "vitest";
import { Abas } from "../src/components/Abas";
import { botaoPeloTexto, clicar, montarNaTela } from "./ajuda/montar-na-tela";

describe("abas", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  const abas = [
    { valor: "conteudo", rotulo: "Conteúdo", conteudo: <p>Os dados do contato</p> },
    { valor: "ajustes", rotulo: "Ajustes", conteudo: <p>As preferências de aviso</p> },
  ];

  it("começa na primeira aba, só com o conteúdo dela à vista", () => {
    montarNaTela(<Abas abas={abas} rotulo="Partes do contato" />);
    expect(botaoPeloTexto("Conteúdo")?.getAttribute("aria-selected")).toBe("true");
    expect(document.body.textContent).toContain("Os dados do contato");
    expect(document.body.textContent).not.toContain("As preferências de aviso");
  });

  it("troca de aba ao clicar", () => {
    montarNaTela(<Abas abas={abas} rotulo="Partes do contato" />);
    clicar(botaoPeloTexto("Ajustes"));
    expect(botaoPeloTexto("Ajustes")?.getAttribute("aria-selected")).toBe("true");
    expect(document.body.textContent).toContain("As preferências de aviso");
  });
});
