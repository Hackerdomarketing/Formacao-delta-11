import type { ComponentType } from "react";
import { Botao } from "../../components/Botao";

// A tela de começo da base: cada tela tem a sua marca (data-tela, a mesma do manifesto da funcionalidade) e uma ação
// principal (data-acao-principal), que o teste das telas procura com a tecla Tab.
export function TelaDeInicio() {
  return (
    <main data-tela="inicio" className="min-h-screen p-8">
      <h1 className="text-2xl font-semibold">Produto</h1>
      <Botao tipo="principal" data-acao-principal className="mt-6">
        Começar
      </Botao>
    </main>
  );
}

// As telas desta funcionalidade, pelo nome que o manifesto dá a cada uma. O aplicativo monta as rotas por aqui.
export const telas: Record<string, ComponentType> = { inicio: TelaDeInicio };
