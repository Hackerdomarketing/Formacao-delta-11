import { act } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AvisoFlutuante } from "../src/components/AvisoFlutuante";
import { botaoPeloTexto, clicar, montarNaTela } from "./ajuda/montar-na-tela";

describe("aviso flutuante", () => {
  afterEach(() => {
    document.body.innerHTML = "";
    vi.useRealTimers();
  });

  it("com Desfazer: desfaz e fecha", () => {
    const aoDesfazer = vi.fn();
    const aoFechar = vi.fn();
    montarNaTela(<AvisoFlutuante mensagem="Contato apagado." aoDesfazer={aoDesfazer} aoFechar={aoFechar} />);
    expect(document.querySelector('[role="status"]')?.textContent).toContain("Contato apagado.");
    clicar(botaoPeloTexto("Desfazer"));
    expect(aoDesfazer).toHaveBeenCalledTimes(1);
    expect(aoFechar).toHaveBeenCalled();
  });

  it("some sozinho depois do tempo dele", () => {
    vi.useFakeTimers();
    const aoFechar = vi.fn();
    montarNaTela(<AvisoFlutuante mensagem="Salvo." aoFechar={aoFechar} duracaoEmMilissegundos={1000} />);
    expect(aoFechar).not.toHaveBeenCalled();
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(aoFechar).toHaveBeenCalledTimes(1);
  });

  it("de falha: é lido na hora pelo leitor de tela", () => {
    montarNaTela(<AvisoFlutuante mensagem="Não deu para salvar." tipo="perigo" aoFechar={() => {}} />);
    expect(document.querySelector('[role="alert"]')?.textContent).toContain("Não deu para salvar.");
  });
});
