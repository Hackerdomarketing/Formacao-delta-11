// A área de rolagem: uma lista ou um painel que rola dentro da tela, com a barra no estilo do produto, feita sobre o Radix.
// A barra de rolagem da página inteira já leva as cores do produto pelo tema (tema.css); esta é para as áreas menores.
import { ScrollArea } from "radix-ui";
import type { ReactNode } from "react";
import { juntarClasses } from "./juntar-classes";

export type PropriedadesDaAreaDeRolagem = {
  children: ReactNode;
  className?: string;
  rotulo?: string;
};

export function AreaDeRolagem({ children, className, rotulo }: PropriedadesDaAreaDeRolagem) {
  const barra =
    "flex touch-none select-none p-0.5 transition data-[orientation=vertical]:w-2.5 data-[orientation=horizontal]:h-2.5 data-[orientation=horizontal]:flex-col";
  return (
    <ScrollArea.Root className={juntarClasses("overflow-hidden", className)}>
      <ScrollArea.Viewport
        className="size-full rounded-[inherit]"
        aria-label={rotulo}
        tabIndex={rotulo ? 0 : undefined}
      >
        {children}
      </ScrollArea.Viewport>
      <ScrollArea.Scrollbar orientation="vertical" className={barra}>
        <ScrollArea.Thumb className="relative flex-1 rounded-full bg-linha hover:bg-texto-secundario" />
      </ScrollArea.Scrollbar>
      <ScrollArea.Scrollbar orientation="horizontal" className={barra}>
        <ScrollArea.Thumb className="relative flex-1 rounded-full bg-linha hover:bg-texto-secundario" />
      </ScrollArea.Scrollbar>
      <ScrollArea.Corner />
    </ScrollArea.Root>
  );
}
