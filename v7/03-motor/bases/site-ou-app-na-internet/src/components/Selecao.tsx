// A caixa de seleção: escolher uma opção numa lista que abre, feita sobre o Radix (teclado, foco, leitor de tela e celular prontos).
// Nunca o <select> do navegador: ele aparece com o desenho do sistema e destoa da tela.
import { IconCheck, IconChevronDown } from "@tabler/icons-react";
import { Select } from "radix-ui";
import { useId } from "react";
import { Icone } from "./Icone";
import { juntarClasses } from "./juntar-classes";

export type OpcaoDaSelecao = { valor: string; rotulo: string; desligada?: boolean };

export type PropriedadesDaSelecao = {
  rotulo: string;
  opcoes: OpcaoDaSelecao[];
  valor?: string;
  aoMudar: (valor: string) => void;
  textoSemEscolha?: string;
  ajuda?: string;
  erro?: string;
  desligada?: boolean;
  nome?: string;
};

export function Selecao({
  rotulo,
  opcoes,
  valor,
  aoMudar,
  textoSemEscolha = "Escolha uma opção",
  ajuda,
  erro,
  desligada,
  nome,
}: PropriedadesDaSelecao) {
  const id = useId();
  const idDaMensagem = `${id}-mensagem`;
  const mensagem = erro ?? ajuda;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-pequeno font-medium text-texto">
        {rotulo}
      </label>
      <Select.Root value={valor} onValueChange={aoMudar} disabled={desligada} name={nome}>
        <Select.Trigger
          id={id}
          aria-invalid={erro ? true : undefined}
          aria-describedby={mensagem ? idDaMensagem : undefined}
          className={juntarClasses(
            "inline-flex h-11 sm:h-10 items-center justify-between gap-2 rounded-medio border bg-superficie px-3 text-corpo text-texto transition",
            "data-[placeholder]:text-texto-secundario disabled:cursor-not-allowed disabled:opacity-60",
            erro ? "border-perigo" : "border-linha",
          )}
        >
          <Select.Value placeholder={textoSemEscolha} />
          <Select.Icon className="text-texto-secundario">
            <Icone icone={IconChevronDown} />
          </Select.Icon>
        </Select.Trigger>
        <Select.Portal>
          <Select.Content
            position="popper"
            sideOffset={4}
            className="z-50 max-h-72 min-w-[var(--radix-select-trigger-width)] overflow-hidden rounded-medio border border-linha bg-superficie shadow-flutuante"
          >
            <Select.Viewport className="p-1">
              {opcoes.map((opcao) => (
                <Select.Item
                  key={opcao.valor}
                  value={opcao.valor}
                  disabled={opcao.desligada}
                  className={juntarClasses(
                    "relative flex h-11 sm:h-9 cursor-pointer select-none items-center rounded-pequeno pl-8 pr-3 text-pequeno text-texto outline-none",
                    "data-[highlighted]:bg-acao-clara data-[disabled]:cursor-not-allowed data-[disabled]:opacity-50",
                  )}
                >
                  <Select.ItemIndicator className="absolute left-2 inline-flex text-acao">
                    <Icone icone={IconCheck} />
                  </Select.ItemIndicator>
                  <Select.ItemText>{opcao.rotulo}</Select.ItemText>
                </Select.Item>
              ))}
            </Select.Viewport>
          </Select.Content>
        </Select.Portal>
      </Select.Root>
      {mensagem && (
        <p id={idDaMensagem} className={juntarClasses("text-legenda", erro ? "text-perigo" : "text-texto-secundario")}>
          {erro && <span aria-hidden="true">⚠ </span>}
          {mensagem}
        </p>
      )}
    </div>
  );
}
