// O menu "…": as ações secundárias de uma tela ou de um item, feito sobre o Radix (teclado, foco e leitor de tela prontos).
import { IconDots } from "@tabler/icons-react";
import { DropdownMenu } from "radix-ui";
import { Icone } from "./Icone";
import { juntarClasses } from "./juntar-classes";

export type AcaoDoMenu = {
  rotulo: string;
  aoEscolher: () => void;
  perigo?: boolean;
  desligada?: boolean;
};

export type PropriedadesDoMenuDeAcoes = {
  acoes: AcaoDoMenu[];
  rotulo?: string;
  aberto?: boolean;
  aoMudarAberto?: (aberto: boolean) => void;
};

export function MenuDeAcoes({ acoes, rotulo = "Mais ações", aberto, aoMudarAberto }: PropriedadesDoMenuDeAcoes) {
  return (
    <DropdownMenu.Root open={aberto} onOpenChange={aoMudarAberto}>
      <DropdownMenu.Trigger
        aria-label={rotulo}
        className="inline-flex size-10 items-center justify-center rounded-medio text-texto-secundario transition hover:bg-acao-clara hover:text-texto"
      >
        <Icone icone={IconDots} />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          sideOffset={4}
          className="min-w-48 rounded-medio border border-linha bg-superficie p-1 shadow-flutuante"
        >
          {acoes.map((acao) => (
            <DropdownMenu.Item
              key={acao.rotulo}
              disabled={acao.desligada}
              onSelect={acao.aoEscolher}
              className={juntarClasses(
                "flex h-11 sm:h-9 cursor-pointer items-center rounded-pequeno px-3 text-pequeno outline-none",
                "data-[highlighted]:bg-acao-clara data-[disabled]:cursor-not-allowed data-[disabled]:opacity-50",
                acao.perigo ? "text-perigo" : "text-texto",
              )}
            >
              {acao.rotulo}
            </DropdownMenu.Item>
          ))}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
