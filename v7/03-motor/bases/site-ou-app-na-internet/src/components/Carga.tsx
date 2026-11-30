// A carga: os quatro estados de tudo o que vem de fora (carregando, falhou, vazio, pronto), cada um desenhado, nunca uma tela quebrada.
import type { ReactNode } from "react";
import { Botao } from "./Botao";
import { Esqueleto } from "./Esqueleto";
import { Vazio } from "./Vazio";

export type EstadoDaCarga<Dados> =
  | { situacao: "carregando" }
  | { situacao: "falhou"; mensagem: string }
  | { situacao: "vazio" }
  | { situacao: "pronto"; dados: Dados };

export type PropriedadesDaCarga<Dados> = {
  estado: EstadoDaCarga<Dados>;
  children: (dados: Dados) => ReactNode;
  esqueleto?: ReactNode;
  vazio?: ReactNode;
  aoTentarDeNovo?: () => void;
};

export function Carga<Dados>({ estado, children, esqueleto, vazio, aoTentarDeNovo }: PropriedadesDaCarga<Dados>) {
  switch (estado.situacao) {
    case "carregando":
      return (
        <div aria-busy="true" aria-live="polite">
          <span className="sr-only">Carregando</span>
          {esqueleto ?? <Esqueleto className="h-24 w-full" />}
        </div>
      );
    case "falhou":
      return (
        <div
          role="alert"
          className="flex flex-col items-start gap-3 rounded-medio bg-perigo-claro p-4 text-pequeno text-perigo"
        >
          <p>
            <span aria-hidden="true">⚠ </span>
            {estado.mensagem}
          </p>
          {aoTentarDeNovo && <Botao onClick={aoTentarDeNovo}>Tentar de novo</Botao>}
        </div>
      );
    case "vazio":
      return <>{vazio ?? <Vazio titulo="Nada por aqui ainda" />}</>;
    case "pronto":
      return <>{children(estado.dados)}</>;
  }
}
