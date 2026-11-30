// O vazio: quando ainda não há nada, a tela diz o que é aquele lugar e qual é o primeiro passo.
import type { ReactNode } from "react";

export type PropriedadesDoVazio = {
  titulo: string;
  explicacao?: string;
  primeiroPasso?: ReactNode;
};

export function Vazio({ titulo, explicacao, primeiroPasso }: PropriedadesDoVazio) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-grande border border-dashed border-linha px-6 py-12 text-center">
      <p className="text-titulo font-semibold">{titulo}</p>
      {explicacao && <p className="max-w-md text-pequeno text-texto-secundario">{explicacao}</p>}
      {primeiroPasso}
    </div>
  );
}
