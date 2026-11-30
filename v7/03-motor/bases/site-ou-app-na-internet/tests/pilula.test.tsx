import { afterEach, describe, expect, it } from "vitest";
import { Pilula } from "../src/components/Pilula";
import { montarNaTela } from "./ajuda/montar-na-tela";

describe("pílula", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("mostra o texto em cada tom", () => {
    const tela = montarNaTela(
      <>
        <Pilula>Rascunho</Pilula>
        <Pilula tom="acao">Novo</Pilula>
        <Pilula tom="sucesso">Publicado</Pilula>
        <Pilula tom="aviso">Quase cheio</Pilula>
        <Pilula tom="perigo">Com erro</Pilula>
      </>,
    );
    const pilulas = [...tela.lugar.querySelectorAll("span")];
    expect(pilulas.map((pilula) => pilula.dataset.tom)).toEqual(["neutro", "acao", "sucesso", "aviso", "perigo"]);
    expect(pilulas[2]?.textContent).toBe("Publicado");
  });
});
