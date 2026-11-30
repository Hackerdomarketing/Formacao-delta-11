// A dica: um texto curto que aparece ao passar o mouse ou chegar pelo teclado, feita sobre o Radix.
import { Tooltip } from "radix-ui";
import type { ReactElement } from "react";

export type PropriedadesDaDica = {
  texto: string;
  children: ReactElement;
  aberta?: boolean;
};

export function Dica({ texto, children, aberta }: PropriedadesDaDica) {
  return (
    <Tooltip.Provider delayDuration={300}>
      <Tooltip.Root open={aberta}>
        <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
        <Tooltip.Portal>
          <Tooltip.Content
            sideOffset={6}
            className="max-w-64 rounded-pequeno bg-texto px-2 py-1 text-legenda text-white shadow-flutuante"
          >
            {texto}
          </Tooltip.Content>
        </Tooltip.Portal>
      </Tooltip.Root>
    </Tooltip.Provider>
  );
}
