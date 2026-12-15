// A escolha única: uma opção entre poucas, todas à vista (o plano, a forma de entrega), feita sobre o Radix.
// Nunca o <input type="radio"> do navegador: ele aparece com o desenho do sistema e destoa da tela.
import { RadioGroup } from "radix-ui";
import { useId } from "react";
import { juntarClasses } from "./juntar-classes";

export type OpcaoDaEscolhaUnica = { valor: string; rotulo: string; descricao?: string; desligada?: boolean };

export type PropriedadesDaEscolhaUnica = {
  rotulo: string;
  opcoes: OpcaoDaEscolhaUnica[];
  valor?: string;
  aoMudar: (valor: string) => void;
  ajuda?: string;
  erro?: string;
  desligada?: boolean;
  nome?: string;
};

export function EscolhaUnica({
  rotulo,
  opcoes,
  valor,
  aoMudar,
  ajuda,
  erro,
  desligada,
  nome,
}: PropriedadesDaEscolhaUnica) {
  const id = useId();
  const idDoRotulo = `${id}-rotulo`;
  const idDaMensagem = `${id}-mensagem`;
  const mensagem = erro ?? ajuda;
  return (
    <div className="flex flex-col gap-1">
      <span id={idDoRotulo} className="text-pequeno font-medium text-texto">
        {rotulo}
      </span>
      <RadioGroup.Root
        value={valor}
        onValueChange={aoMudar}
        disabled={desligada}
        name={nome}
        aria-labelledby={idDoRotulo}
        aria-invalid={erro ? true : undefined}
        aria-describedby={mensagem ? idDaMensagem : undefined}
        className="flex flex-col gap-1"
      >
        {opcoes.map((opcao) => {
          const idDaOpcao = `${id}-${opcao.valor}`;
          return (
            <div key={opcao.valor} className="flex min-h-11 sm:min-h-8 items-start gap-2 py-1">
              <RadioGroup.Item
                id={idDaOpcao}
                value={opcao.valor}
                disabled={opcao.desligada}
                className={juntarClasses(
                  "mt-0.5 inline-flex size-5 shrink-0 items-center justify-center rounded-full border bg-superficie transition",
                  "data-[state=checked]:border-acao disabled:cursor-not-allowed disabled:opacity-60",
                  erro ? "border-perigo" : "border-linha",
                )}
              >
                <RadioGroup.Indicator className="size-2.5 rounded-full bg-acao" />
              </RadioGroup.Item>
              <label htmlFor={idDaOpcao} className="flex cursor-pointer flex-col">
                <span className="text-pequeno text-texto">{opcao.rotulo}</span>
                {opcao.descricao && <span className="text-legenda text-texto-secundario">{opcao.descricao}</span>}
              </label>
            </div>
          );
        })}
      </RadioGroup.Root>
      {mensagem && (
        <p id={idDaMensagem} className={juntarClasses("text-legenda", erro ? "text-perigo" : "text-texto-secundario")}>
          {erro && <span aria-hidden="true">⚠ </span>}
          {mensagem}
        </p>
      )}
    </div>
  );
}
