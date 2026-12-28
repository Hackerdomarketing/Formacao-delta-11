// Gera tests/telas.json a partir dos manifestos das funcionalidades (src/features/<nome>/manifesto-da-funcionalidade.json).
// O teste das fotos lê o tests/telas.json; ninguém o edita à mão.
//   node scripts/gerar-telas.mjs             grava o arquivo, só quando ele mudou (o teste e as fotos rodam isto antes)
//   node scripts/gerar-telas.mjs --conferir  só confere: sai com erro se o arquivo não bate com os manifestos
import { existsSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..");
const pastaDasFuncionalidades = join(raiz, "src", "features");
const nomeDoManifesto = "manifesto-da-funcionalidade.json";
const destino = join(raiz, "tests", "telas.json");

function parar(mensagem) {
  console.error(mensagem);
  process.exit(1);
}

function lerOsManifestos() {
  if (!existsSync(pastaDasFuncionalidades)) return [];
  return readdirSync(pastaDasFuncionalidades, { withFileTypes: true })
    .filter(
      (entrada) => entrada.isDirectory() && existsSync(join(pastaDasFuncionalidades, entrada.name, nomeDoManifesto)),
    )
    .map((entrada) => entrada.name)
    .sort()
    .map((pasta) => {
      const arquivo = join(pastaDasFuncionalidades, pasta, nomeDoManifesto);
      try {
        return { pasta, manifesto: JSON.parse(readFileSync(arquivo, "utf8")) };
      } catch (erro) {
        return parar(`src/features/${pasta}/${nomeDoManifesto} não é um JSON válido: ${erro.message}`);
      }
    });
}

const assuntosDeSeguranca = [
  "login-ou-permissao",
  "dado-pessoal",
  "dinheiro",
  "envio-de-arquivo",
  "chave-ou-segredo",
  "dado-de-fora",
];

function conferirOsAssuntosDeSeguranca(pasta, manifesto) {
  const assuntos = manifesto.assuntos_de_seguranca;
  if (!Array.isArray(assuntos) || !assuntos.every((assunto) => assuntosDeSeguranca.includes(assunto))) {
    parar(
      `src/features/${pasta}/${nomeDoManifesto}: "assuntos_de_seguranca" tem de ser uma lista (vazia quando não toca nenhum) só com: ${assuntosDeSeguranca.join(", ")}.`,
    );
  }
}

function montarAsTelas(manifestos) {
  const saida = { telas: [], ligacoes: [], tarefas: [] };
  const donaDaTela = new Map();
  for (const { pasta, manifesto } of manifestos) {
    conferirOsAssuntosDeSeguranca(pasta, manifesto);
    for (const tela of manifesto.telas ?? []) {
      if (donaDaTela.has(tela.nome)) {
        parar(
          `A tela "${tela.nome}" está em dois manifestos: src/features/${donaDaTela.get(tela.nome)} e src/features/${pasta}.`,
        );
      }
      donaDaTela.set(tela.nome, pasta);
      saida.telas.push({
        nome: tela.nome,
        endereco: tela.endereco,
        estados: tela.estados ?? [],
        tem_de_aparecer: tela.tem_de_aparecer ?? [],
      });
    }
    saida.ligacoes.push(...(manifesto.ligacoes ?? []));
    saida.tarefas.push(...(manifesto.tarefas ?? []));
    if (manifesto.entrar) {
      if (saida.entrar) parar(`Dois manifestos declaram "entrar"; só um pode (o segundo: src/features/${pasta}).`);
      saida.entrar = manifesto.entrar;
    }
  }
  return saida;
}

// A comparação é pelo sentido (as mesmas informações), não letra por letra: o padronizador pode mudar a forma do arquivo.
function emOrdem(valor) {
  if (Array.isArray(valor)) return valor.map(emOrdem);
  if (valor && typeof valor === "object") {
    return Object.fromEntries(
      Object.keys(valor)
        .sort()
        .map((chave) => [chave, emOrdem(valor[chave])]),
    );
  }
  return valor;
}

const gerado = montarAsTelas(lerOsManifestos());

function oArquivoDizOMesmo() {
  try {
    return JSON.stringify(emOrdem(JSON.parse(readFileSync(destino, "utf8")))) === JSON.stringify(emOrdem(gerado));
  } catch {
    return false;
  }
}

if (process.argv.includes("--conferir")) {
  if (!existsSync(destino)) parar("tests/telas.json não existe. Rode: npm run gerar-telas");
  if (!oArquivoDizOMesmo()) {
    parar("tests/telas.json não bate com os manifestos das funcionalidades. Rode: npm run gerar-telas");
  }
  console.log("tests/telas.json bate com os manifestos das funcionalidades.");
} else if (oArquivoDizOMesmo()) {
  console.log(`tests/telas.json já em dia: ${gerado.telas.length} tela(s).`);
} else {
  // Várias equipes rodam o teste ao mesmo tempo na mesma pasta: o arquivo novo nasce ao lado e troca de lugar inteiro,
  // para ninguém ler a lista pela metade.
  const texto = `${JSON.stringify(gerado, null, 2)}\n`;
  const provisorio = `${destino}.${process.pid}.provisorio`;
  writeFileSync(provisorio, texto);
  try {
    renameSync(provisorio, destino);
  } catch {
    writeFileSync(destino, texto); // no Windows a troca falha se outro programa está com o arquivo aberto
    rmSync(provisorio, { force: true });
  }
  console.log(`tests/telas.json gerado: ${gerado.telas.length} tela(s).`);
}
