// A prova das funcionalidades, guiada pelos manifestos (marca que a conferência do Delta-11 procura:
// simuladas-fora-da-versao-publicada). Roda sem navegador, nos três sistemas. Funcionalidade nova não edita este
// arquivo: ele lê os manifestos que existirem.
import type { ComponentType } from "react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Rotas } from "../src/app/App";
import {
  assuntosDeSeguranca,
  caminhoDoEndereco,
  type Funcionalidade,
  funcionalidades,
  type Manifesto,
} from "../src/app/funcionalidades";
import { chaveLigadaNoValor, type Pessoa, trocarFonteDasChaves } from "../src/chaves/chaves";
import { montarNaTela } from "./ajuda/montar-na-tela";

let desmontar = () => {};

afterEach(() => {
  desmontar();
  desmontar = () => {};
  trocarFonteDasChaves(null);
  vi.unstubAllEnvs();
});

function dadosDeExemplo(ligados: boolean) {
  vi.stubEnv("VITE_DADOS_DE_EXEMPLO", ligados ? "1" : "");
  vi.stubEnv("DADOS_DE_EXEMPLO", ligados ? "1" : "");
}

// Abre o endereço no aplicativo e diz se a tela com esse nome ficou à vista.
function telaAVista(lista: Funcionalidade[], endereco: string, nome: string, pessoa?: Pessoa): boolean {
  desmontar();
  const tela = montarNaTela(
    <MemoryRouter initialEntries={[endereco]}>
      <Rotas lista={lista} pessoa={pessoa} />
    </MemoryRouter>,
  );
  desmontar = tela.desmontar;
  return tela.lugar.querySelector(`[data-tela="${nome}"]`) !== null;
}

const TelaDaProvaSimulada: ComponentType = () => <main data-tela="prova-simulada">prova</main>;
const TelaDaProvaComChave: ComponentType = () => <main data-tela="prova-com-chave">prova</main>;
const TelaDaProvaSemChave: ComponentType = () => <main data-tela="prova-sem-chave">prova</main>;

function funcionalidadeDeProva(nome: string, Tela: ComponentType, mudancas: Partial<Manifesto>): Funcionalidade {
  return {
    manifesto: {
      nome,
      implementacao: "real",
      chave: null,
      assuntos_de_seguranca: [],
      telas: [{ nome, endereco: `/${nome}` }],
      ...mudancas,
    },
    telas: { [nome]: Tela },
  };
}

describe("a regra de quem vê o quê", () => {
  const simulada = funcionalidadeDeProva("prova-simulada", TelaDaProvaSimulada, { implementacao: "simulada" });
  const comChave = funcionalidadeDeProva("prova-com-chave", TelaDaProvaComChave, {
    chave: { nome: "prova-com-chave", responsavel: "dono do produto", retirar_ate: "2099-12-31" },
  });
  const semChave = funcionalidadeDeProva("prova-sem-chave", TelaDaProvaSemChave, {});

  it("funcionalidade simulada não aparece com os dados de exemplo desligados (a versão publicada)", () => {
    dadosDeExemplo(false);
    trocarFonteDasChaves(() => true);
    expect(telaAVista([simulada], "/prova-simulada", "prova-simulada")).toBe(false);
  });

  it("funcionalidade simulada aparece com os dados de exemplo ligados (o teste das fotos)", () => {
    dadosDeExemplo(true);
    expect(telaAVista([simulada], "/prova-simulada", "prova-simulada")).toBe(true);
  });

  it("funcionalidade real sem chave aparece para todos", () => {
    dadosDeExemplo(false);
    expect(telaAVista([semChave], "/prova-sem-chave", "prova-sem-chave")).toBe(true);
  });

  it("funcionalidade com chave nasce desligada e só aparece com a chave ligada", () => {
    dadosDeExemplo(false);
    expect(telaAVista([comChave], "/prova-com-chave", "prova-com-chave")).toBe(false);
    trocarFonteDasChaves((chave) => chave === "prova-com-chave");
    expect(telaAVista([comChave], "/prova-com-chave", "prova-com-chave")).toBe(true);
  });

  it("a chave por pessoa ou grupo mostra a quem foi liberado e esconde dos outros, na mesma versão", () => {
    dadosDeExemplo(false);
    trocarFonteDasChaves((_chave, pessoa) => chaveLigadaNoValor({ grupos: ["beta"], pessoas: ["pessoa-1"] }, pessoa));
    expect(telaAVista([comChave], "/prova-com-chave", "prova-com-chave", { grupos: ["beta"] })).toBe(true);
    expect(telaAVista([comChave], "/prova-com-chave", "prova-com-chave", { id: "pessoa-1" })).toBe(true);
    expect(telaAVista([comChave], "/prova-com-chave", "prova-com-chave", { id: "pessoa-2", grupos: ["todos"] })).toBe(
      false,
    );
    expect(telaAVista([comChave], "/prova-com-chave", "prova-com-chave")).toBe(false);
  });
});

describe("as funcionalidades deste produto", () => {
  it("cada manifesto diz o nome, se é simulada ou real, a chave, as telas e os assuntos de segurança (lista só com os seis valores)", () => {
    expect(funcionalidades.length).toBeGreaterThan(0);
    for (const { manifesto } of funcionalidades) {
      expect(manifesto.nome, "o nome da funcionalidade").toMatch(/\S/);
      expect(["simulada", "real"], `implementacao de ${manifesto.nome}`).toContain(manifesto.implementacao);
      expect(Array.isArray(manifesto.telas), `telas de ${manifesto.nome}`).toBe(true);
      expect(Array.isArray(manifesto.assuntos_de_seguranca), `assuntos_de_seguranca de ${manifesto.nome}`).toBe(true);
      for (const assunto of manifesto.assuntos_de_seguranca) {
        expect(assuntosDeSeguranca, `assunto de segurança de ${manifesto.nome}`).toContain(assunto);
      }
      if (manifesto.chave !== null) {
        expect(manifesto.chave.nome, `nome da chave de ${manifesto.nome}`).toMatch(/\S/);
        expect(manifesto.chave.responsavel, `responsável pela chave de ${manifesto.nome}`).toMatch(/\S/);
        expect(manifesto.chave.retirar_ate, `data de retirada da chave de ${manifesto.nome}`).toMatch(
          /^\d{4}-\d{2}-\d{2}$/,
        );
      }
    }
  });

  it("cada tela declarada existe em telas.tsx, e nenhum nome ou caminho serve a duas telas", () => {
    const nomes = new Set<string>();
    const donaDoCaminho = new Map<string, string>();
    for (const { manifesto, telas } of funcionalidades) {
      for (const tela of manifesto.telas) {
        expect(telas[tela.nome], `a tela ${tela.nome} em src/features/${manifesto.nome}/telas.tsx`).toBeTypeOf(
          "function",
        );
        expect(nomes.has(tela.nome), `o nome de tela ${tela.nome} repetido`).toBe(false);
        nomes.add(tela.nome);
        for (const endereco of [tela.endereco, ...(tela.estados ?? []).map((estado) => estado.endereco)]) {
          const caminho = caminhoDoEndereco(endereco);
          expect(donaDoCaminho.get(caminho) ?? tela.nome, `o caminho ${caminho}`).toBe(tela.nome);
          donaDoCaminho.set(caminho, tela.nome);
        }
      }
    }
  });

  it("com os dados de exemplo desligados, nenhuma tela de funcionalidade simulada fica à vista", () => {
    dadosDeExemplo(false);
    trocarFonteDasChaves(() => true);
    for (const { manifesto } of funcionalidades.filter((uma) => uma.manifesto.implementacao !== "real")) {
      for (const tela of manifesto.telas) {
        expect(telaAVista(funcionalidades, tela.endereco, tela.nome), `a tela simulada ${tela.nome}`).toBe(false);
      }
    }
  });

  it("cada chave é provada nas duas posições: ligada mostra as telas, desligada esconde", () => {
    dadosDeExemplo(false);
    for (const { manifesto } of funcionalidades) {
      const chave = manifesto.chave;
      if (manifesto.implementacao !== "real" || chave === null) continue;
      for (const tela of manifesto.telas) {
        trocarFonteDasChaves((nome) => nome !== chave.nome);
        expect(telaAVista(funcionalidades, tela.endereco, tela.nome), `${tela.nome} com a chave desligada`).toBe(false);
        trocarFonteDasChaves((nome) => nome === chave.nome);
        expect(telaAVista(funcionalidades, tela.endereco, tela.nome), `${tela.nome} com a chave ligada`).toBe(true);
      }
    }
  });
});
