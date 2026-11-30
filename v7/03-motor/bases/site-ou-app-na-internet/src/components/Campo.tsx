// O campo de texto: o rótulo sempre à vista, a ajuda embaixo e o erro no lugar da ajuda, com uma marca que não depende da cor.
import { type InputHTMLAttributes, useId } from "react";
import { juntarClasses } from "./juntar-classes";

export type PropriedadesDoCampo = InputHTMLAttributes<HTMLInputElement> & {
  rotulo: string;
  ajuda?: string;
  erro?: string;
};

export function Campo({ rotulo, ajuda, erro, id, className, ...resto }: PropriedadesDoCampo) {
  const idGerado = useId();
  const idDoCampo = id ?? idGerado;
  const idDaMensagem = `${idDoCampo}-mensagem`;
  const mensagem = erro ?? ajuda;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={idDoCampo} className="text-pequeno font-medium text-texto">
        {rotulo}
      </label>
      <input
        id={idDoCampo}
        aria-invalid={erro ? true : undefined}
        aria-describedby={mensagem ? idDaMensagem : undefined}
        {...resto}
        className={juntarClasses(
          "h-11 sm:h-10 rounded-medio border bg-superficie px-3 text-corpo text-texto transition",
          "placeholder:text-texto-secundario disabled:cursor-not-allowed disabled:opacity-60",
          erro ? "border-perigo" : "border-linha",
          className,
        )}
      />
      {mensagem && (
        <p id={idDaMensagem} className={juntarClasses("text-legenda", erro ? "text-perigo" : "text-texto-secundario")}>
          {erro && <span aria-hidden="true">⚠ </span>}
          {mensagem}
        </p>
      )}
    </div>
  );
}
