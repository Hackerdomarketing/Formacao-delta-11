// O segmentado: botões colados para escolher uma opção entre poucas (computador ou celular, lista ou grade), feito sobre o Radix.
import { ToggleGroup } from "radix-ui";

export type OpcaoDoSegmentado = { valor: string; rotulo: string };

export type PropriedadesDoSegmentado = {
  opcoes: OpcaoDoSegmentado[];
  valor: string;
  aoMudar: (valor: string) => void;
  rotulo: string;
};

export function Segmentado({ opcoes, valor, aoMudar, rotulo }: PropriedadesDoSegmentado) {
  return (
    <ToggleGroup.Root
      type="single"
      value={valor}
      onValueChange={(novo) => novo && aoMudar(novo)}
      aria-label={rotulo}
      className="inline-flex rounded-medio border border-linha bg-fundo p-0.5"
    >
      {opcoes.map((opcao) => (
        <ToggleGroup.Item
          key={opcao.valor}
          value={opcao.valor}
          className="h-11 sm:h-8 rounded-pequeno px-3 text-pequeno text-texto-secundario transition data-[state=on]:bg-superficie data-[state=on]:font-medium data-[state=on]:text-texto data-[state=on]:ring-1 data-[state=on]:ring-linha"
        >
          {opcao.rotulo}
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  );
}
