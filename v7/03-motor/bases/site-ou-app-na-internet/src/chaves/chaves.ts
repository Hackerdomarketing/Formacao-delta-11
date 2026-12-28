// O ponto único das chaves de funcionalidade. Nenhuma tela decide sozinha se aparece: quem monta as telas pergunta aqui.
// Toda chave nasce desligada: o que não está escrito em chaves.json vale como desligado.
//
// Em chaves.json, cada chave tem um destes valores:
//   true                                    ligada para todos (a chave geral)
//   false, ou a chave ausente               desligada
//   { "grupos": [...], "pessoas": [...] }   ligada só para esses grupos e essas pessoas (produto com login)
//
// Produto com servidor troca a fonte (trocarFonteDasChaves) por uma que lê a resposta do servidor: assim o dono liga e
// desliga sem publicar de novo. A chave esconde a tela; o que o servidor entrega continua protegido pelo servidor.
import arquivo from "./chaves.json";

export type Pessoa = { id?: string; grupos?: string[] };
export type FonteDasChaves = (chave: string, pessoa?: Pessoa) => boolean;
type ValorDaChave = boolean | { grupos?: string[]; pessoas?: string[] } | undefined;

export function chaveLigadaNoValor(valor: ValorDaChave, pessoa?: Pessoa): boolean {
  if (typeof valor === "boolean" || valor === undefined || valor === null) return valor === true;
  const pelaPessoa = pessoa?.id !== undefined && (valor.pessoas ?? []).includes(pessoa.id);
  const peloGrupo = (pessoa?.grupos ?? []).some((grupo) => (valor.grupos ?? []).includes(grupo));
  return pelaPessoa || peloGrupo;
}

const fonteDoArquivo: FonteDasChaves = (chave, pessoa) =>
  chaveLigadaNoValor((arquivo as Record<string, ValorDaChave>)[chave], pessoa);

let fonte: FonteDasChaves = fonteDoArquivo;

export function chaveLigada(chave: string, pessoa?: Pessoa): boolean {
  return fonte(chave, pessoa) === true;
}

// Troca de onde as chaves são lidas; `null` volta ao arquivo.
export function trocarFonteDasChaves(nova: FonteDasChaves | null): void {
  fonte = nova ?? fonteDoArquivo;
}
