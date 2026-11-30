// A gaveta: um painel que entra pela lateral (detalhes, filtros, ajustes) sem tirar a pessoa da tela, feita sobre o Radix.
import { IconX } from "@tabler/icons-react";
import { Dialog } from "radix-ui";
import type { ReactNode } from "react";
import { Icone } from "./Icone";

export type PropriedadesDaGaveta = {
  aberta: boolean;
  aoMudarAberta: (aberta: boolean) => void;
  titulo: string;
  children?: ReactNode;
};

export function Gaveta({ aberta, aoMudarAberta, titulo, children }: PropriedadesDaGaveta) {
  return (
    <Dialog.Root open={aberta} onOpenChange={aoMudarAberta}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-black/30" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed top-0 right-0 flex h-full w-full max-w-md flex-col gap-4 overflow-auto bg-superficie p-6 shadow-flutuante"
        >
          <div className="flex items-center justify-between gap-4">
            <Dialog.Title className="text-titulo font-semibold">{titulo}</Dialog.Title>
            <Dialog.Close aria-label="Fechar" className="rounded-pequeno p-1 text-texto-secundario hover:bg-acao-clara">
              <Icone icone={IconX} />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
