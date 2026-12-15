// A caixa de marcar: sim ou não para uma coisa (aceitar os termos, lembrar de mim), feita sobre o Radix.
// Nunca o <input type="checkbox"> do navegador: ele aparece com o desenho do sistema e destoa da tela.
import { IconCheck, IconMinus } from "@tabler/icons-react";
import { Checkbox } from "radix-ui";
import { useId } from "react";
import { Icone } from "./Icone";
import { juntarClasses } from "./juntar-classes";

export type PropriedadesDaCaixaDeMarcar = {
  rotulo: string;
  marcada: boolean | "indeterminate";
  aoMudar: (marcada: boolean) => void;
  ajuda?: string;
  erro?: string;
  desligada?: boolean;
  nome?: string;
};

export function CaixaDeMarcar({ rotulo, marcada, aoMudar, ajuda, erro, desligada, nome }: PropriedadesDaCaixaDeMarcar) {
  const id = useId();
  const idDaMensagem = `${id}-mensagem`;
  const mensagem = erro ?? ajuda;
  return (
    <div className="flex flex-col gap-1">
      <div className="flex min-h-11 sm:min-h-8 items-center gap-2">
        <Checkbox.Root
          id={id}
          name={nome}
          checked={marcada}
          onCheckedChange={(novo) => aoMudar(novo === true)}
          disabled={desligada}
          aria-invalid={erro ? true : undefined}
          aria-describedby={mensagem ? idDaMensagem : undefined}
          className={juntarClasses(
            "inline-flex size-5 shrink-0 items-center justify-center rounded-pequeno border bg-superficie text-superficie transition",
            "data-[state=checked]:border-acao data-[state=checked]:bg-acao data-[state=indeterminate]:border-acao data-[state=indeterminate]:bg-acao",
            "disabled:cursor-not-allowed disabled:opacity-60",
            erro ? "border-perigo" : "border-linha",
          )}
        >
          <Checkbox.Indicator className="inline-flex">
            <Icone icone={marcada === "indeterminate" ? IconMinus : IconCheck} tamanho={14} />
          </Checkbox.Indicator>
        </Checkbox.Root>
        <label htmlFor={id} className="cursor-pointer text-pequeno text-texto">
          {rotulo}
        </label>
      </div>
      {mensagem && (
        <p id={idDaMensagem} className={juntarClasses("text-legenda", erro ? "text-perigo" : "text-texto-secundario")}>
          {erro && <span aria-hidden="true">⚠ </span>}
          {mensagem}
        </p>
      )}
    </div>
  );
}
