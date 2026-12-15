// O envio de arquivo: um botão do produto que abre o escolher-arquivo, mostra o que foi escolhido e aceita arrastar e soltar.
// O campo de arquivo do navegador fica escondido (sr-only): é a única peça crua permitida, porque só ele abre o escolher-arquivo.
import { IconUpload, IconX } from "@tabler/icons-react";
import { type DragEvent, useId, useRef, useState } from "react";
import { Icone } from "./Icone";
import { juntarClasses } from "./juntar-classes";

export type PropriedadesDoArquivo = {
  rotulo: string;
  aoMudar: (arquivos: File[]) => void;
  aceita?: string;
  varios?: boolean;
  textoDoBotao?: string;
  ajuda?: string;
  erro?: string;
  desligado?: boolean;
  nome?: string;
};

export function Arquivo({
  rotulo,
  aoMudar,
  aceita,
  varios,
  textoDoBotao = "Escolher arquivo",
  ajuda,
  erro,
  desligado,
  nome,
}: PropriedadesDoArquivo) {
  const id = useId();
  const idDaMensagem = `${id}-mensagem`;
  const mensagem = erro ?? ajuda;
  const campo = useRef<HTMLInputElement>(null);
  const [escolhidos, setEscolhidos] = useState<File[]>([]);
  const [arrastando, setArrastando] = useState(false);

  function guardar(lista: FileList | null) {
    const arquivos = lista ? Array.from(lista).slice(0, varios ? undefined : 1) : [];
    setEscolhidos(arquivos);
    aoMudar(arquivos);
  }

  function limpar() {
    if (campo.current) campo.current.value = "";
    guardar(null);
  }

  function soltar(evento: DragEvent<HTMLDivElement>) {
    evento.preventDefault();
    setArrastando(false);
    if (!desligado) guardar(evento.dataTransfer.files);
  }

  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-pequeno font-medium text-texto">
        {rotulo}
      </label>
      {/* biome-ignore lint/a11y/noStaticElementInteractions: soltar o arquivo é atalho; o botão abaixo faz o mesmo pelo teclado */}
      <div
        onDragOver={(evento) => {
          evento.preventDefault();
          setArrastando(true);
        }}
        onDragLeave={() => setArrastando(false)}
        onDrop={soltar}
        className={juntarClasses(
          "flex flex-wrap items-center gap-3 rounded-medio border border-dashed bg-superficie p-3 transition",
          arrastando ? "border-acao bg-acao-clara" : erro ? "border-perigo" : "border-linha",
        )}
      >
        <input
          ref={campo}
          id={id}
          name={nome}
          type="file"
          accept={aceita}
          multiple={varios}
          disabled={desligado}
          aria-invalid={erro ? true : undefined}
          aria-describedby={mensagem ? idDaMensagem : undefined}
          onChange={(evento) => guardar(evento.target.files)}
          className="sr-only"
        />
        <button
          type="button"
          disabled={desligado}
          onClick={() => campo.current?.click()}
          className="inline-flex h-11 sm:h-9 items-center gap-2 rounded-medio border border-linha bg-fundo px-3 text-pequeno font-medium text-texto transition hover:bg-acao-clara disabled:cursor-not-allowed disabled:opacity-60"
        >
          <Icone icone={IconUpload} tamanho={16} />
          {textoDoBotao}
        </button>
        {escolhidos.length > 0 ? (
          <span className="flex min-w-0 items-center gap-1 text-pequeno text-texto">
            <span className="truncate">{escolhidos.map((arquivo) => arquivo.name).join(", ")}</span>
            <button
              type="button"
              onClick={limpar}
              aria-label="Tirar o arquivo escolhido"
              className="inline-flex size-8 items-center justify-center rounded-pequeno text-texto-secundario hover:bg-acao-clara hover:text-texto"
            >
              <Icone icone={IconX} tamanho={16} />
            </button>
          </span>
        ) : (
          <span className="text-pequeno text-texto-secundario">ou arraste para cá</span>
        )}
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
