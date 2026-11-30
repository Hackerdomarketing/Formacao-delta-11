// O ícone, pela peça de ícones da base (Tabler). Sem rótulo, é enfeite e o leitor de tela o pula; com rótulo, ele é lido.
import type { ComponentType } from "react";

type PropriedadesDoIconeDaTabler = {
  size?: number | string;
  stroke?: number | string;
  className?: string;
  "aria-hidden"?: boolean;
  "aria-label"?: string;
  role?: string;
};

export type PropriedadesDoIcone = {
  icone: ComponentType<PropriedadesDoIconeDaTabler>;
  tamanho?: number;
  rotulo?: string;
  className?: string;
};

export function Icone({ icone: DesenhoDoIcone, tamanho = 20, rotulo, className }: PropriedadesDoIcone) {
  return rotulo ? (
    <DesenhoDoIcone size={tamanho} stroke={1.75} className={className} role="img" aria-label={rotulo} />
  ) : (
    <DesenhoDoIcone size={tamanho} stroke={1.75} className={className} aria-hidden={true} />
  );
}
