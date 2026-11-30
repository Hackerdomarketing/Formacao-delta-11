// O aviso flutuante: confirma o que acabou de acontecer, no canto da tela, sem parar a pessoa; com "Desfazer" quando dá para voltar.
import { useEffect } from "react";
import { juntarClasses } from "./juntar-classes";

export type TipoDeAviso = "informa" | "sucesso" | "perigo";

export type PropriedadesDoAvisoFlutuante = {
  mensagem: string;
  aoFechar: () => void;
  aoDesfazer?: () => void;
  tipo?: TipoDeAviso;
  duracaoEmMilissegundos?: number;
};

const marcaPorTipo: Record<TipoDeAviso, string> = {
  informa: "border-l-acao",
  sucesso: "border-l-sucesso",
  perigo: "border-l-perigo",
};

export function AvisoFlutuante({
  mensagem,
  aoFechar,
  aoDesfazer,
  tipo = "informa",
  duracaoEmMilissegundos = 6000,
}: PropriedadesDoAvisoFlutuante) {
  useEffect(() => {
    const relogio = setTimeout(aoFechar, duracaoEmMilissegundos);
    return () => clearTimeout(relogio);
  }, [aoFechar, duracaoEmMilissegundos]);

  return (
    <div
      role={tipo === "perigo" ? "alert" : "status"}
      className={juntarClasses(
        "fixed right-4 bottom-4 flex max-w-sm items-center gap-3 rounded-medio border border-l-4 border-linha bg-superficie px-4 py-3 text-pequeno shadow-flutuante",
        marcaPorTipo[tipo],
      )}
    >
      <span className="flex-1">{mensagem}</span>
      {aoDesfazer && (
        <button
          type="button"
          className="font-medium text-acao hover:underline"
          onClick={() => {
            aoDesfazer();
            aoFechar();
          }}
        >
          Desfazer
        </button>
      )}
      <button
        type="button"
        aria-label="Fechar aviso"
        className="text-texto-secundario hover:text-texto"
        onClick={aoFechar}
      >
        ×
      </button>
    </div>
  );
}
