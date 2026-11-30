import { afterEach, describe, expect, it, vi } from "vitest";
import { Carga, type EstadoDaCarga } from "../src/components/Carga";
import { botaoPeloTexto, clicar, montarNaTela } from "./ajuda/montar-na-tela";

describe("carga", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  function tela(estado: EstadoDaCarga<string[]>, aoTentarDeNovo?: () => void) {
    return montarNaTela(
      <Carga estado={estado} aoTentarDeNovo={aoTentarDeNovo}>
        {(nomes) => (
          <ul>
            {nomes.map((nome) => (
              <li key={nome}>{nome}</li>
            ))}
          </ul>
        )}
      </Carga>,
    );
  }

  it("carregando: guarda o espaço e avisa que está carregando", () => {
    const montada = tela({ situacao: "carregando" });
    expect(montada.lugar.querySelector('[aria-busy="true"]')).not.toBeNull();
    expect(montada.lugar.querySelector("[data-esqueleto]")).not.toBeNull();
  });

  it("falhou: diz a frase e oferece a saída", () => {
    const aoTentarDeNovo = vi.fn();
    const montada = tela({ situacao: "falhou", mensagem: "Não deu para abrir os contatos." }, aoTentarDeNovo);
    expect(montada.lugar.querySelector('[role="alert"]')?.textContent).toContain("Não deu para abrir os contatos.");
    clicar(botaoPeloTexto("Tentar de novo"));
    expect(aoTentarDeNovo).toHaveBeenCalledTimes(1);
  });

  it("vazio: mostra o vazio, não uma lista em branco", () => {
    const montada = tela({ situacao: "vazio" });
    expect(montada.lugar.textContent).toContain("Nada por aqui ainda");
    expect(montada.lugar.querySelector("ul")).toBeNull();
  });

  it("pronto: mostra os dados", () => {
    const montada = tela({ situacao: "pronto", dados: ["Ana", "Bruno"] });
    expect([...montada.lugar.querySelectorAll("li")].map((item) => item.textContent)).toEqual(["Ana", "Bruno"]);
  });
});
