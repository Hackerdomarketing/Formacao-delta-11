import { afterEach, describe, expect, it } from "vitest";
import { Campo } from "../src/components/Campo";
import { montarNaTela } from "./ajuda/montar-na-tela";

describe("campo", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("normal: o rótulo aponta para o campo e a ajuda o descreve", () => {
    const tela = montarNaTela(<Campo rotulo="Nome" ajuda="Como você quer ser chamado." />);
    const campo = tela.lugar.querySelector("input");
    const rotulo = tela.lugar.querySelector("label");
    expect(rotulo?.htmlFor).toBe(campo?.id);
    expect(campo?.getAttribute("aria-invalid")).toBeNull();
    const ajuda = document.getElementById(campo?.getAttribute("aria-describedby") ?? "");
    expect(ajuda?.textContent).toBe("Como você quer ser chamado.");
  });

  it("com erro: marca o campo como inválido e mostra o erro no lugar da ajuda", () => {
    const tela = montarNaTela(<Campo rotulo="E-mail" ajuda="O seu e-mail." erro="Falta o @ no e-mail." />);
    const campo = tela.lugar.querySelector("input");
    expect(campo?.getAttribute("aria-invalid")).toBe("true");
    const mensagem = document.getElementById(campo?.getAttribute("aria-describedby") ?? "");
    expect(mensagem?.textContent).toContain("Falta o @ no e-mail.");
    expect(tela.lugar.textContent).not.toContain("O seu e-mail.");
  });

  it("desligado: não aceita digitação", () => {
    const tela = montarNaTela(<Campo rotulo="Código" disabled />);
    expect(tela.lugar.querySelector("input")?.disabled).toBe(true);
  });
});
