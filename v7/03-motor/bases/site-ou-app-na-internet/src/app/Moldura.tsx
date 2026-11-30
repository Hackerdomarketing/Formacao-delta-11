// A moldura de toda tela: uma barra única no alto, com a trilha de onde a pessoa está e as ações da tela; o conteúdo vem embaixo.
import type { ReactNode } from "react";

export type PassoDaTrilha = { rotulo: string; endereco?: string };

export type PropriedadesDaMoldura = {
  trilha: PassoDaTrilha[];
  acoes?: ReactNode;
  children?: ReactNode;
};

export function Moldura({ trilha, acoes, children }: PropriedadesDaMoldura) {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 flex h-14 items-center justify-between gap-4 border-b border-linha bg-superficie px-4">
        <nav aria-label="Onde você está">
          <ol className="flex items-center gap-2 text-pequeno">
            {trilha.map((passo, posicao) => {
              const ultimo = posicao === trilha.length - 1;
              return (
                <li key={`${passo.rotulo}-${passo.endereco ?? ""}`} className="flex items-center gap-2">
                  {posicao > 0 && (
                    <span aria-hidden="true" className="text-texto-secundario">
                      /
                    </span>
                  )}
                  {ultimo || !passo.endereco ? (
                    <span
                      aria-current={ultimo ? "page" : undefined}
                      className={ultimo ? "font-medium text-texto" : "text-texto-secundario"}
                    >
                      {passo.rotulo}
                    </span>
                  ) : (
                    <a href={passo.endereco} className="text-texto-secundario hover:text-texto">
                      {passo.rotulo}
                    </a>
                  )}
                </li>
              );
            })}
          </ol>
        </nav>
        {acoes && <div className="flex items-center gap-2">{acoes}</div>}
      </header>
      <main className="flex-1 p-4 md:p-6">{children}</main>
    </div>
  );
}
