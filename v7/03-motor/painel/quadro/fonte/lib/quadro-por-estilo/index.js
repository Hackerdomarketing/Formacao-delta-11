// A aparência do quadro, um arquivo por estilo. O PIXEL de um estilo mexe só em <id>.js: devolve o que troca, e o resto fica como a
// fórmula (../estilo-quadro.js) fez a partir do estilo do mapa. A função roda uma vez por coluna e recebe:
//   S     o estilo do mapa, já com os ajustes da pessoa. S.box.fill: solid, outline, none, underline, highlight, watercolor, balloon, doodle,
//         wavy ou sketch. S.line: mode (mono, branch, node, fixed), color, width, dash, tip (none, dot, arrow), glow. Mais S.text, S.root e S.palette
//   n     o número da coluna, de 0 em diante;   faixa   a cor que a pessoa deu à coluna, em hex (null na área)
//   faixas  as cores de todas as colunas, em ordem e em hex (faixas[n] é a faixa). null na área e onde elas não são conhecidas. Só para ler.
//         Ex.: const temAmarela = faixas?.some((f) => matiz(f) > 55 && matiz(f) < 115 && viveza(f) > 0.04)
//   cor   a cor da paleta que cabe a esta coluna: a mais parecida com a faixa, sem repetir entre faixas diferentes enquanto houver cor livre;
//         na faixa cinza, a que sobra (de preferência a que nenhuma faixa do menu pediria), com vermelho e rosa por último
//   base  a receita que a fórmula fez para esta coluna, com todos os valores prontos, para partir dela (base.cartao.fundo...)
// O QUE DEFINIR (cor em qualquer formato, também transparente; medida em px, só o número; o resto é texto de CSS)
//   area      fundo, padrao (background-image), tamanho (background-size), texto (dica, "+ Coluna", cabeçalho da Lista). Só vale a da coluna 0
//   coluna    fundo, padrao, tamanho (malha, pauta ou cortiça dentro da coluna), borda, espessura, traco (solid, dashed, dotted), raio, sombra,
//             texto (nome na recolhida), secundario ("+ Adicionar cartão")
//   cabecalho fundo ('transparent' tira), texto, linha (a divisória; neutra, sem a cor do galho), espessura, traco, ponta (none, dot, arrow; sem ela, a seta do mapa vale e a bolinha não), sinal (só
//             imagem, antes e depois, como no cartão: fita, oval, pincelada; com outra chave, como tintas ou lista, o sinal inteiro fica de fora).
//             EM BLOCO, recuado e arredondado como a ideia central do mapa: margem (dos lados; 9 = a largura dos cartões) e raio (sem ele, o canto da
//             ideia central). Só com fundo de outra cor que a da coluna. A divisória e a ponta somem, e antes e depois se medem pelo bloco. Vale
//             na recolhida e na prévia. Ex.: { fundo: S.root.bg, texto: S.root.fg, margem: 9 }; se S.root.shape for none ou circle, sem os três
//             limite: a cor da pílula do número que passou do limite (só com cabeçalho cheio; sem ela, o fundo do cartão)
//             secundario: a cor do número e do "⋯" (só com cabeçalho cheio; sem ela, a do nome)
//   nome      o nome da coluna: fonte, tamanho, peso, caixa (none, uppercase), espaco (letter-spacing)
//   cartao    fundo, borda, espessura, traco (+ double), raio, contorno (um raio por canto, '20px 12px 18px 10px/12px 20px 10px 18px', ou
//             até três que se revezam entre os cartões), sombra, sombraMouse, fundoMouse, folga [direita, embaixo]
//             tracoMouse: o traço com o mouse em cima (solid, dashed, dotted, double). Ex.: { traco: 'dashed', tracoMouse: 'solid' }
//             concluido: quanto da cor fica no cartão concluído, de 0.4 a 1 (a base escolhe 0.55, ou 0.78 em coluna escura ou de cor viva)
//   titulo    cor, fonte, tamanho, altura (de linha), peso, espaco, lado (left, center, right), caixa (none, uppercase; sai none mesmo que o mapa use
//             maiúsculas; vale no cartão, na Lista e no novo cartão). Ex.: { caixa: S.text.caps ? 'uppercase' : 'none', espaco: '.03em' }
//   dados     cor, fonte (geist, inter, grotesk, work, nunito, mono, jet, serif, lora, patrick), tamanho, etiqueta, etiquetaTexto, circulo, circuloTexto,
//             botao e botaoTexto (o "Adicionar" do novo cartão; sem eles, repete o círculo). A letra e o tamanho valem também em "+ Coluna",
//             "Adicionar", "Esc fecha", na dica do pé e no cabeçalho da Lista
//             alerta: a cor da pílula atrás do atraso e de "Bloqueado", no cartão e na Lista. Sem ela, a base a põe sozinha onde o vermelho deixaria de
//             parecer vermelho. Ex.: { alerta: '#fff8ea' }. Se circulo e circuloTexto vêm juntos e a sigla se lê, o círculo pode ser discreto
//   lista     a linha da Lista: fundo, borda, imagem, marca (atrás do título), regua (embaixo dos nomes das colunas da Lista; um fundo de CSS inteiro,
//             ou a peça pronta regua(cor, px)). Uma por quadro: só vale a da coluna 0, como em area.
//             cabecalho, cabecalhoTexto, cabecalhoRaio (0 a 22) e cabecalhoSombra: os nomes das colunas da Lista dentro de um bloco cheio de 32 px, no lugar
//             da régua. Ex.: { cabecalho: S.root.bg, cabecalhoTexto: S.root.fg, cabecalhoRaio: 22 }. cabecalhoImagem: um degradê por cima desse bloco, de
//             beira a beira; sai junto com `cabecalho`. Ex.: { cabecalho: cores[0], cabecalhoImagem: `linear-gradient(90deg,${cores.join()})` }
//             Sem bloco, cabecalhoRaio é o canto da linha dos nomes, que corta a régua que vai até a beira: 0 a deixa inteira
//             fundoMouse: o fundo da linha com o mouse (sem ele, o do cartão, quando a linha tem o mesmo fundo dele). Linha com borda da cor do fundo não tem
//             contorno, e a imagem vai até a beira: cor no pé pede no-repeat border-box, ou se repete no alto. Ex.: 'linear-gradient(...) no-repeat border-box'
//             tinta: a cor que a imagem deixa atrás dos dados, para a base medir a letra e a bolinha contra ela. Ex.: { imagem, tinta: misturar(folha, cor, 0.7) }
//   sinal     a marca do estilo, TROCADA INTEIRA: para somar, { ...base.sinal, ...sublinhado(cor) }; para tirar, {}. Prontas em pecas.js: sublinhado,
//             marcaTexto, mancha, segundoTraco, deslocado, giz, papel, fita, balao; `desenho` faz um traço livre. Para inventar: imagem (fundos do
//             cartão), linha (border-bottom do título), marca (atrás de cada linha do título), tintas [toda cor que passa atrás de texto], folga,
//             lista (imagem na Lista), previa { imagem, marca, sombra }, antes e depois (camadas: margem = inset, largura, altura, fundo, borda, raio,
//             giro = transform, sombra, recorte = clip-path, naFrente, alterna = espelha num cartão a cada três). Camada sem largura nem altura e com
//             margem negativa é um contorno solto: some enquanto o cartão tem o foco do teclado, para não cruzar o anel
// LIMITES. concluido 0.4 a 1; raio e contorno 9 a 22 (no cabeçalho, raio 0 a 22 e margem 0 a 9); tamanho 12 a 28 (dados, 11 a 14); altura 1.1 a 2.2; espessura 0 a 6. Valor em formato errado sai no console.
// LETRAS (id: pesos). geist, inter 400 500 600 700; work 400 500 600; nunito 500 600 700 800; grotesk 500 700; serif, lora, jet 400 600; playfair
//   600 800; mono 400 500 600; caveat 500 700; kalam 400 700; amatic 700; bangers, quill, patrick, marker 400.
// O QUE A BASE GARANTE. Texto a 4,5:1 e sinais a 3:1: a cor que não lê é corrigida sozinha. Trocar borda, fundo ou sombra refaz o que sai deles
//   (sombra do mouse, sinal, Lista). Margens e faixa não mudam aqui.
//   O cartão que pesa pela cor, do fundo ou da mancha, perde parte dela no concluído, até onde tudo ainda se lê; o que pesa pela sombra dura a leva a meio
//   caminho da coluna; o que é só papel branco e traço preto afina o traço para 1 px. O arquivado é tracejado, ou pontilhado de 2 px onde o cartão já é tracejado.
//   Atraso, "Bloqueado" e limite saem em peso 700 se a letra dos dados o tem, senão em 600, e ganham uma placa atrás onde o vermelho viraria branco ou preto.
//   O nome no cabeçalho cheio e na Lista em bloco se lê também contra as cores do degradê que vai de ponta a ponta neles (sinal.imagem, cabecalhoImagem). Fio,
//   risco, desenho em SVG e camada com posição ou tamanho não contam.
//   A cor de `tintas` que não está escrita em nenhum desenho do sinal acompanha o cartão: se a pessoa troca o fundo dele, ela muda o mesmo tanto.
//   O bloco ganha um fio de 1 px só quando o ajuste da pessoa o deixa mais apagado do que de fábrica. O sublinhado do título some no cartão que só tem título.
//   O campo do novo cartão repete a imagem do cartão, menos as camadas presas ao pé. A arquivada da Lista guarda a imagem da linha, fraca como na concluída.
//   O que passa só atrás do título (sinal.marca) não conta para a leitura dos dados: ponha em imagem, antes ou depois o que passa atrás deles.
//   No concluído, a base enfraquece sozinha o risco, o contorno, a marca atrás do título, a etiqueta, o círculo, a imagem da Lista e o contorno solto do sinal.
//   Imagem do cartão sem `tintas` recua sob um véu de 45% da cor do cartão; com `tintas`, perde essas cores, o que fica melhor.
//   Com o mouse, o cartão claro sem fundoMouse leva 7% da cor do galho, e todo fundoMouse, o seu ou o da base, vai só até onde título, dados, etiqueta, alerta e
//   concluído ainda se leem. Na Lista, muda o fundo e o contorno da linha, na cor dela, e a concluída segue fraca. A bolinha que some na linha muda para um tom que se vê.
//   Ao renomear a coluna, sai do cabeçalho o que cruzaria o campo: o contorno solto e os fios a mais de 4 px do pé.
// QUANDO A PESSOA AJUSTA O ESTILO. O que ela muda aparece; o que ela não tocou fica como você fez. Valor que sai de S, cor, faixa ou base acompanha o ajuste
//   e fica sempre: é o melhor caminho. Valor fixo só sai quando ela muda o que ele representa: a caixa, a cor do cartão; a cor do texto, a dos dados e a do
//   título; a linha, a divisória; a letra, a letra. A paleta não tira nada num estilo que não a usa. Se ela muda só o que está em volta (o fundo do mapa, por
//   exemplo), fica o que vem de outra cor de S ou da faixa e a cor do bloco com `margem`, e sai a outra cor escrita à mão. Medidas ficam.
//   Se ela muda a ideia central, o sinal do cabeçalho que sai de outra cor de S ou da faixa fica; no bloco com `margem`, só fica o que acompanha a ideia central.
//   Se a caixa que ela escolheu (doodle, sketch) usa a mesma camada do seu sinal, o seu passa para a outra: as duas aparecem.
// REGRAS. Nada fora da função, nem `await`. Erro dentro dela só devolve este estilo à fórmula. Um estilo nunca importa outro: da Comunidade, copie.
// VER. python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py node tests/toque/estilos-do-quadro/fotografar.mjs <id> '<pasta>/{id}' 5301 src/app/public/lib/quadro-por-estilo/<id>.js
// EXEMPLO
//   import { misturar, papel, sublinhado } from './pecas.js';
//   export const receita = ({ S, cor, base }) => ({ cartao: { fundo: misturar(base.cartao.fundo, cor, 0.08), raio: 12 }, dados: { fonte: 'lora' },
//     sinal: { ...papel(S.text.color), ...sublinhado(cor, 2) } });
import { COMMUNITY } from '../styles.js';
import { assinaturaVisual } from '../visual-guardado.js';
import * as grafite from './grafite.js';
import * as corporativo from './corporativo.js';
import * as editorial from './editorial.js';
import * as blueprint from './blueprint.js';
import * as tinta from './tinta.js';
import * as pena from './pena.js';
import * as rabisco from './rabisco.js';
import * as sketchnote from './sketchnote.js';
import * as caderno from './caderno.js';
import * as lousa from './lousa.js';
import * as brutalista from './brutalista.js';
import * as neon from './neon.js';
import * as terminal from './terminal.js';
import * as pastel from './pastel.js';
import * as aquarela from './aquarela.js';
import * as recorte from './recorte.js';
import * as manga from './manga.js';
import * as selva from './selva.js';
import * as slide from './slide.js';
import * as colorido from './colorido.js';
import * as c1 from './c1.js';
import * as c2 from './c2.js';
import * as c3 from './c3.js';
import * as c4 from './c4.js';
import * as c5 from './c5.js';
import * as c6 from './c6.js';
import * as c7 from './c7.js';
import * as c8 from './c8.js';
import * as c9 from './c9.js';
import * as c10 from './c10.js';
import * as c11 from './c11.js';
import * as c12 from './c12.js';
import * as c13 from './c13.js';
import * as c14 from './c14.js';
import * as c15 from './c15.js';

const ARQUIVOS = { grafite, corporativo, editorial, blueprint, tinta, pena, rabisco, sketchnote, caderno, lousa, brutalista, neon, terminal, pastel, aquarela, recorte, manga, selva, slide, colorido, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, c13, c14, c15 };

// Qual arquivo vale para um visual já limpo, e qual é o estilo sem ajuste, para saber o que a pessoa mudou. O da Comunidade é
// reconhecido por `origemDesign` ou, nos quadros antigos sem a origem, por ser igual ao publicado. O pessoal usa o da base dele.
export function arquivoDoEstilo(limpo) {
  if (typeof limpo === 'string') return { id: limpo, referencia: limpo };
  const assinatura = limpo.origemDesign ? null : assinaturaVisual(limpo);
  const c = COMMUNITY.find((x) => (limpo.origemDesign ? x.id === limpo.origemDesign : assinaturaVisual(x.visual) === assinatura));
  return c ? { id: c.id, referencia: c.visual } : { id: limpo.base, referencia: limpo.base };
}

const avisados = new Set();
export function receitaDoArquivo(id, contexto) {
  try {
    const r = ARQUIVOS[id]?.receita?.(contexto);
    return r && typeof r === 'object' ? r : null;
  } catch (e) {
    if (!avisados.has(id)) { avisados.add(id); console.error(`O arquivo do estilo "${id}" falhou; o quadro usa a fórmula.`, e); }
    return null;
  }
}
