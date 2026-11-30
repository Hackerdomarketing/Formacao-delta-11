// A marca de versão (Camada 7 do produto): grava a versão do package.json e a hora em public/versao.json, que o produto mostra.
import { readFileSync, writeFileSync } from "node:fs";

const { version } = JSON.parse(readFileSync("package.json", "utf-8"));
writeFileSync(
  "public/versao.json",
  `${JSON.stringify({ versao: version, marcada_em: new Date().toISOString() }, null, 2)}\n`,
);
console.log(`Versão ${version} marcada em public/versao.json.`);
