// A cópia de segurança (Camada 7 do produto): copia a pasta de dados do produto para copias-de-seguranca/<data-hora>/.
// A pasta de dados é a que as regras do produto disserem (padrão: dados/).
import { cpSync, existsSync, mkdirSync } from "node:fs";
import { join } from "node:path";

const dados = process.env.PASTA_DE_DADOS ?? "dados";
if (!existsSync(dados)) {
  console.log(`Nada a copiar: a pasta ${dados}/ não existe.`);
  process.exit(0);
}
const destino = join("copias-de-seguranca", new Date().toISOString().replace(/[:.]/g, "-"));
mkdirSync(destino, { recursive: true });
cpSync(dados, join(destino, dados), { recursive: true });
console.log(`Cópia de segurança gravada em ${destino}/.`);
