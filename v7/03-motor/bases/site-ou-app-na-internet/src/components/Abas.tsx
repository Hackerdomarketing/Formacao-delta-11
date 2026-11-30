// As abas: partes da mesma tela, uma à vista por vez, com setas do teclado, feitas sobre o Radix.
import { Tabs } from "radix-ui";
import type { ReactNode } from "react";

export type Aba = { valor: string; rotulo: string; conteudo: ReactNode };

export type PropriedadesDasAbas = {
  abas: Aba[];
  valorInicial?: string;
  rotulo: string;
};

export function Abas({ abas, valorInicial, rotulo }: PropriedadesDasAbas) {
  return (
    <Tabs.Root defaultValue={valorInicial ?? abas[0]?.valor} className="flex flex-col gap-4">
      <Tabs.List aria-label={rotulo} className="flex gap-1 border-b border-linha">
        {abas.map((aba) => (
          <Tabs.Trigger
            key={aba.valor}
            value={aba.valor}
            className="-mb-px border-b-2 border-transparent px-3 py-2 text-pequeno font-medium text-texto-secundario transition data-[state=active]:border-acao data-[state=active]:text-texto"
          >
            {aba.rotulo}
          </Tabs.Trigger>
        ))}
      </Tabs.List>
      {abas.map((aba) => (
        <Tabs.Content key={aba.valor} value={aba.valor}>
          {aba.conteudo}
        </Tabs.Content>
      ))}
    </Tabs.Root>
  );
}
