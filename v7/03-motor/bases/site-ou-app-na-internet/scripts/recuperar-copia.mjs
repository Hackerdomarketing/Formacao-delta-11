// Recuperar a cópia de segurança (Camada 7 do produto): repõe a cópia mais recente na pasta de dados e confere que cada arquivo
// voltou igual. Antes de repor, guarda os dados de agora como mais uma cópia (nada se perde se a cópia reposta for a errada).
// Para repor uma cópia que não é a mais recente: npm run recuperar-copia -- <nome da pasta da cópia>
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync } from "node:fs";
import { join } from "node:path";

const dados = process.env.PASTA_DE_DADOS ?? "dados";
const pasta = "copias-de-seguranca";
const copias = existsSync(pasta)
  ? readdirSync(pasta)
      .filter((nome) => existsSync(join(pasta, nome, dados)))
      .sort()
  : [];
// Sem nome, a mais recente feita pela cópia de segurança (a guardada antes de uma recuperação só volta se for pedida pelo nome).
const escolhida = process.argv[2] ?? copias.filter((nome) => !nome.endsWith("-antes-de-recuperar")).at(-1);
if (!escolhida || !copias.includes(escolhida)) {
  console.error(
    escolhida ? `Não achei a cópia ${escolhida} em ${pasta}/.` : "Não há cópia de segurança para recuperar.",
  );
  process.exit(1);
}
const origem = join(pasta, escolhida, dados);

if (existsSync(dados)) {
  const guarda = join(pasta, `${new Date().toISOString().replace(/[:.]/g, "-")}-antes-de-recuperar`);
  mkdirSync(guarda, { recursive: true });
  cpSync(dados, join(guarda, dados), { recursive: true });
  console.log(`Os dados de agora foram guardados em ${guarda}/.`);
}
rmSync(dados, { recursive: true, force: true });
cpSync(origem, dados, { recursive: true });

const arquivos = (raiz) =>
  readdirSync(raiz, { recursive: true })
    .map(String)
    .filter((arquivo) => statSync(join(raiz, arquivo)).isFile());
const naCopia = arquivos(origem);
const diferentes = naCopia.filter(
  (arquivo) =>
    !existsSync(join(dados, arquivo)) ||
    !readFileSync(join(origem, arquivo)).equals(readFileSync(join(dados, arquivo))),
);
const sobrando = arquivos(dados).filter((arquivo) => !naCopia.includes(arquivo));
if (diferentes.length || sobrando.length) {
  console.error(
    `A recuperação não bateu. Diferentes: ${diferentes.join(", ") || "nenhum"}. Sobrando: ${sobrando.join(", ") || "nenhum"}.`,
  );
  process.exit(1);
}
console.log(`A cópia ${escolhida} voltou para ${dados}/ e foi conferida: ${naCopia.length} arquivo(s) iguais.`);
