// O botão do produto: uma ação principal por tela; o resto é secundário, discreto ou vai para o menu "…".
import type { ButtonHTMLAttributes } from "react";
import { juntarClasses } from "./juntar-classes";

export type TipoDeBotao = "principal" | "secundario" | "discreto" | "perigo";

const aparenciaPorTipo: Record<TipoDeBotao, string> = {
  principal: "bg-acao text-white hover:brightness-110",
  secundario: "bg-superficie text-texto border border-linha hover:bg-fundo",
  discreto: "bg-transparent text-texto-secundario hover:bg-acao-clara hover:text-texto",
  perigo: "bg-perigo text-white hover:brightness-110",
};

export type PropriedadesDoBotao = ButtonHTMLAttributes<HTMLButtonElement> & {
  tipo?: TipoDeBotao;
  carregando?: boolean;
};

export function Botao({
  tipo = "secundario",
  carregando = false,
  disabled,
  className,
  children,
  ...resto
}: PropriedadesDoBotao) {
  return (
    <button
      type="button"
      {...resto}
      disabled={disabled || carregando}
      aria-busy={carregando || undefined}
      data-tipo={tipo}
      className={juntarClasses(
        "inline-flex h-11 sm:h-10 items-center justify-center gap-2 rounded-medio px-4 text-pequeno font-medium transition",
        "disabled:cursor-not-allowed disabled:opacity-60",
        aparenciaPorTipo[tipo],
        className,
      )}
    >
      {carregando && (
        <span
          aria-hidden="true"
          className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      )}
      <span>{children}</span>
      {carregando && <span className="sr-only">Carregando</span>}
    </button>
  );
}
