// A janela: aparece por cima da tela, prende o foco dentro dela e fecha com Esc, feita sobre o Radix.
import { IconX } from "@tabler/icons-react";
import { Dialog } from "radix-ui";
import type { ReactNode } from "react";
import { Icone } from "./Icone";

export type PropriedadesDaJanela = {
  aberta: boolean;
  aoMudarAberta: (aberta: boolean) => void;
  titulo: string;
  descricao?: string;
  rodape?: ReactNode;
  children?: ReactNode;
};

export function Janela({ aberta, aoMudarAberta, titulo, descricao, rodape, children }: PropriedadesDaJanela) {
  return (
    <Dialog.Root open={aberta} onOpenChange={aoMudarAberta}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-black/40" />
        <Dialog.Content
          {...(descricao ? {} : { "aria-describedby": undefined })}
          className="fixed top-1/2 left-1/2 flex max-h-[85vh] w-[calc(100vw-32px)] max-w-lg -translate-x-1/2 -translate-y-1/2 flex-col gap-4 overflow-auto rounded-grande bg-superficie p-6 shadow-flutuante"
        >
          <div className="flex items-start justify-between gap-4">
            <div className="flex flex-col gap-1">
              <Dialog.Title className="text-titulo font-semibold">{titulo}</Dialog.Title>
              {descricao && (
                <Dialog.Description className="text-pequeno text-texto-secundario">{descricao}</Dialog.Description>
              )}
            </div>
            <Dialog.Close aria-label="Fechar" className="rounded-pequeno p-1 text-texto-secundario hover:bg-acao-clara">
              <Icone icone={IconX} />
            </Dialog.Close>
          </div>
          {children}
          {rodape && <div className="flex justify-end gap-2">{rodape}</div>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
