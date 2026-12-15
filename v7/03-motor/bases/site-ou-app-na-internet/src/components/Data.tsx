// A data: um campo do produto que abre o calendário (react-day-picker) numa caixa flutuante do Radix.
// Nunca o <input type="date"> do navegador: cada sistema o desenha de um jeito e ele destoa da tela.
import { IconCalendar } from "@tabler/icons-react";
import { Popover } from "radix-ui";
import { useId, useState } from "react";
import { DayPicker } from "react-day-picker";
import { ptBR } from "react-day-picker/locale";
import { Icone } from "./Icone";
import { juntarClasses } from "./juntar-classes";

export type PropriedadesDaData = {
  rotulo: string;
  valor?: Date;
  aoMudar: (data: Date | undefined) => void;
  textoSemData?: string;
  antesDe?: Date;
  depoisDe?: Date;
  ajuda?: string;
  erro?: string;
  desligada?: boolean;
};

const formatoDaData = new Intl.DateTimeFormat("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric" });

export function Data({
  rotulo,
  valor,
  aoMudar,
  textoSemData = "Escolha a data",
  antesDe,
  depoisDe,
  ajuda,
  erro,
  desligada,
}: PropriedadesDaData) {
  const id = useId();
  const idDaMensagem = `${id}-mensagem`;
  const mensagem = erro ?? ajuda;
  const [aberto, setAberto] = useState(false);
  const foraDoPrazo = [...(depoisDe ? [{ before: depoisDe }] : []), ...(antesDe ? [{ after: antesDe }] : [])];
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-pequeno font-medium text-texto">
        {rotulo}
      </label>
      <Popover.Root open={aberto} onOpenChange={setAberto}>
        <Popover.Trigger
          id={id}
          disabled={desligada}
          aria-invalid={erro ? true : undefined}
          aria-describedby={mensagem ? idDaMensagem : undefined}
          className={juntarClasses(
            "inline-flex h-11 sm:h-10 items-center justify-between gap-2 rounded-medio border bg-superficie px-3 text-corpo transition",
            "disabled:cursor-not-allowed disabled:opacity-60",
            valor ? "text-texto" : "text-texto-secundario",
            erro ? "border-perigo" : "border-linha",
          )}
        >
          {valor ? formatoDaData.format(valor) : textoSemData}
          <Icone icone={IconCalendar} className="text-texto-secundario" />
        </Popover.Trigger>
        <Popover.Portal>
          <Popover.Content
            sideOffset={4}
            align="start"
            className="z-50 rounded-medio border border-linha bg-superficie p-3 shadow-flutuante"
          >
            <DayPicker
              mode="single"
              locale={ptBR}
              selected={valor}
              defaultMonth={valor}
              disabled={foraDoPrazo}
              onSelect={(data) => {
                aoMudar(data);
                setAberto(false);
              }}
              classNames={{
                months: "flex flex-col",
                month_caption: "mb-2 flex h-9 items-center justify-center text-pequeno font-semibold text-texto",
                nav: "absolute right-3 top-3 flex gap-1",
                button_previous:
                  "inline-flex size-9 items-center justify-center rounded-pequeno text-texto-secundario hover:bg-acao-clara",
                button_next:
                  "inline-flex size-9 items-center justify-center rounded-pequeno text-texto-secundario hover:bg-acao-clara",
                weekday: "size-10 text-legenda font-medium text-texto-secundario",
                day: "p-0 text-center",
                day_button: "size-10 rounded-pequeno text-pequeno text-texto transition hover:bg-acao-clara",
                selected: "[&>button]:bg-acao [&>button]:text-superficie [&>button]:hover:bg-acao",
                today: "[&>button]:font-semibold [&>button]:text-acao",
                outside: "opacity-40",
                disabled: "opacity-30 [&>button]:cursor-not-allowed [&>button]:hover:bg-transparent",
                chevron: "size-4 fill-current",
              }}
            />
          </Popover.Content>
        </Popover.Portal>
      </Popover.Root>
      {mensagem && (
        <p id={idDaMensagem} className={juntarClasses("text-legenda", erro ? "text-perigo" : "text-texto-secundario")}>
          {erro && <span aria-hidden="true">⚠ </span>}
          {mensagem}
        </p>
      )}
    </div>
  );
}
