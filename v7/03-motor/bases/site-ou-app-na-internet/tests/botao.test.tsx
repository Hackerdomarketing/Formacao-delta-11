import { afterEach, describe, expect, it, vi } from "vitest";
import { Botao } from "../src/components/Botao";
import { clicar, montarNaTela } from "./ajuda/montar-na-tela";

describe("botão", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("tem os quatro tipos e age ao clicar", () => {
    const aoClicar = vi.fn();
    const tela = montarNaTela(
      <>
        <Botao tipo="principal" onClick={aoClicar}>
          Salvar
        </Botao>
        <Botao tipo="secundario">Cancelar</Botao>
        <Botao tipo="discreto">Ver mais</Botao>
        <Botao tipo="perigo">Apagar</Botao>
      </>,
    );
    const tipos = [...tela.lugar.querySelectorAll("button")].map((botao) => botao.dataset.tipo);
    expect(tipos).toEqual(["principal", "secundario", "discreto", "perigo"]);
    clicar(tela.lugar.querySelector("button"));
    expect(aoClicar).toHaveBeenCalledTimes(1);
  });

  it("carregando: fica desligado, avisa o leitor de tela e não age", () => {
    const aoClicar = vi.fn();
    const tela = montarNaTela(
      <Botao tipo="principal" carregando onClick={aoClicar}>
        Salvar
      </Botao>,
    );
    const botao = tela.lugar.querySelector("button");
    expect(botao?.disabled).toBe(true);
    expect(botao?.getAttribute("aria-busy")).toBe("true");
    expect(botao?.textContent).toContain("Carregando");
    clicar(botao);
    expect(aoClicar).not.toHaveBeenCalled();
  });
});
