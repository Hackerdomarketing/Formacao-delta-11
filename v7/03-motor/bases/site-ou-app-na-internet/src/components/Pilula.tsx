// A pílula: uma etiqueta curta de situação (publicado, rascunho, com erro).
import type { ReactNode } from "react";
import { juntarClasses } from "./juntar-classes";

export type TomDaPilula = "neutro" | "acao" | "sucesso" | "aviso" | "perigo";

const aparenciaPorTom: Record<TomDaPilula, string> = {
  neutro: "bg-fundo text-texto-secundario border border-linha",
  acao: "bg-acao-clara text-acao",
  sucesso: "bg-sucesso-claro text-sucesso",
  aviso: "bg-aviso-claro text-aviso",
  perigo: "bg-perigo-claro text-perigo",
};

export function Pilula({ tom = "neutro", children }: { tom?: TomDaPilula; children: ReactNode }) {
  return (
    <span
      data-tom={tom}
      className={juntarClasses(
        "inline-flex items-center rounded-full px-2 py-0.5 text-legenda font-medium",
        aparenciaPorTom[tom],
      )}
    >
      {children}
    </span>
  );
}
