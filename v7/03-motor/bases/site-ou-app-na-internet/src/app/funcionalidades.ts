// Lê o manifesto de cada funcionalidade (src/features/<nome>/manifesto-da-funcionalidade.json) e as telas dela
// (src/features/<nome>/telas.tsx) e diz quais telas o aplicativo monta. Funcionalidade nova não edita este arquivo:
// basta a pasta dela existir.
import type { ComponentType } from "react";
import { chaveLigada, type Pessoa } from "../chaves/chaves";
import { dadosDeExemploLigados } from "../lib/dados-de-exemplo";

export type EstadoDaTela = { nome: string; endereco: string };
export type TelaDoManifesto = { nome: string; endereco: string; estados?: EstadoDaTela[]; tem_de_aparecer?: string[] };
export type ChaveDaFuncionalidade = { nome: string; responsavel: string; retirar_ate: string };
export const assuntosDeSeguranca = [
  "login-ou-permissao",
  "dado-pessoal",
  "dinheiro",
  "envio-de-arquivo",
  "chave-ou-segredo",
  "dado-de-fora",
] as const;
export type AssuntoDeSeguranca = (typeof assuntosDeSeguranca)[number];
export type Manifesto = {
  nome: string;
  // "simulada": ainda mostra dados de exemplo no lugar do funcionamento real. "real": funciona de verdade.
  implementacao: "simulada" | "real";
  // null: sem chave, a funcionalidade faz parte do produto para todos.
  chave: ChaveDaFuncionalidade | null;
  // os assuntos de segurança que a funcionalidade toca (lista vazia quando não toca nenhum)
  assuntos_de_seguranca: AssuntoDeSeguranca[];
  telas: TelaDoManifesto[];
  ligacoes?: { origem: string; texto: string; destino?: string; fora?: string }[];
  tarefas?: { tarefa: string; de: string; ate: string }[];
  entrar?: { endereco: string; campos: Record<string, string>; botao: string };
};
export type Funcionalidade = { manifesto: Manifesto; telas: Record<string, ComponentType> };
export type TelaMontada = { nome: string; caminho: string; Componente: ComponentType };

const manifestos = import.meta.glob<Manifesto>("../features/*/manifesto-da-funcionalidade.json", {
  eager: true,
  import: "default",
});
const modulosDeTelas = import.meta.glob<{ telas?: Record<string, ComponentType> }>("../features/*/telas.tsx", {
  eager: true,
});

export const funcionalidades: Funcionalidade[] = Object.keys(manifestos)
  .sort()
  .map((arquivo) => ({
    manifesto: manifestos[arquivo],
    telas: modulosDeTelas[arquivo.replace("manifesto-da-funcionalidade.json", "telas.tsx")]?.telas ?? {},
  }));

// A regra única de quem vê o quê. Com os dados de exemplo ligados (o teste das fotos), tudo aparece. Sem eles
// (a versão publicada): funcionalidade simulada nunca aparece; a real aparece se não tem chave ou se a chave dela
// está ligada para esta pessoa.
export function funcionalidadeVisivel(manifesto: Manifesto, pessoa?: Pessoa): boolean {
  if (dadosDeExemploLigados()) return true;
  if (manifesto.implementacao !== "real") return false;
  return manifesto.chave === null || chaveLigada(manifesto.chave.nome, pessoa);
}

// O caminho de um endereço, sem o que vem depois de "?" ou "#" (um estado da tela pode morar no mesmo caminho).
export function caminhoDoEndereco(endereco: string): string {
  return endereco.split(/[?#]/)[0] || "/";
}

// As telas que o aplicativo monta agora, uma por caminho (o primeiro que declarar o caminho fica com ele).
export function telasVisiveis(lista: Funcionalidade[] = funcionalidades, pessoa?: Pessoa): TelaMontada[] {
  const porCaminho = new Map<string, TelaMontada>();
  for (const { manifesto, telas } of lista) {
    if (!funcionalidadeVisivel(manifesto, pessoa)) continue;
    for (const tela of manifesto.telas) {
      const Componente = telas[tela.nome];
      if (!Componente) continue;
      for (const endereco of [tela.endereco, ...(tela.estados ?? []).map((estado) => estado.endereco)]) {
        const caminho = caminhoDoEndereco(endereco);
        if (!porCaminho.has(caminho)) porCaminho.set(caminho, { nome: tela.nome, caminho, Componente });
      }
    }
  }
  return [...porCaminho.values()];
}
