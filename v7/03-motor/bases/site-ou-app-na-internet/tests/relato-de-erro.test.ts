import { describe, expect, it } from "vitest";
import { registrarErro, relatosDeErro } from "../src/lib/relato-de-erro";

describe("relato de erro", () => {
  it("guarda a mensagem do erro com a hora", () => {
    const relato = registrarErro(new Error("falhou ao salvar"));
    expect(relato.mensagem).toBe("falhou ao salvar");
    expect(relatosDeErro()).toContainEqual(relato);
  });
});
