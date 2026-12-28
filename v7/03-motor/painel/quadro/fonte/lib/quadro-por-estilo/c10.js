// Shōnen, no quadro (da Comunidade, sobre Mangá / HQ): a retícula de impressão dentro da coluna, na cor da faixa. O balão, a letra e a linha
// preta vêm da fórmula. Sem a pílula e o amarelo do Mangá e sem a sombra dura do Brutalista.
import { distancia, legivel, misturar, regua, viveza } from './pecas.js';

// Os pontos nascem no canto de baixo, à direita, e diminuem na diagonal até sumir, como na impressão: a cor é uma só, e o tamanho é que faz o claro.
// Cada diagonal é um traço de pontos do mesmo tamanho. As medidas são em px e se contam do canto, em coluna de qualquer altura:
//   passo    de um ponto ao outro, na horizontal (a malha fica a 45 graus);   raio   o do maior ponto, o do canto
//   menor    o diâmetro abaixo do qual o ponto não sai;   alcance  até onde eles vão. O texto do pé da coluna (280 px) acaba perto de 127, e com 150 os pontos somem em 130
const pontos = (id, passo, raio, alcance, menor = 0) => {
  let tracos = '';
  for (let soma = passo / 2; soma < alcance; soma += passo) {
    const [a, b] = [passo / 4, soma - passo / 4];
    const largo = 2 * raio * (1 - soma / alcance) ** 0.7;
    if (largo >= menor) tracos += `<path d="M${-a} ${-b}L${-b - 0.1} ${-a + 0.1}" stroke-width="${largo.toFixed(2)}"/>`;
  }
  return `<g id="${id}" stroke-dasharray="0 ${(passo / Math.SQRT2).toFixed(4)}">${tracos}</g>`;
};
// Dentro do recorte, nada sobe ao cabeçalho. A recolhida (44 px) fica lisa: ali o nome ocupa a coluna inteira. A prévia do painel, que tem uns
// 90 px antes de reduzida a 40%, usa pontos maiores e mais juntos do canto: os da coluna virariam uma névoa.
// A coluna vazia do celular (138 px, sem "+ Adicionar cartão") empurra a retícula para o canto, senão ela encosta em "Nenhum cartão ainda".
// Na coluna sem cartões, a caixa tracejada tapa os pontos, como um cartão taparia: `papel` é o fundo da coluna, e `raio`, o canto da caixa. Ela só existe
// nas alturas dessa coluna, a do computador e a do celular: nas outras, um cartão baixo deixaria à mostra um pedaço sem pontos.
const reticula = (cor, papel, raio) => `url("data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg">'
  + '<style>#p{display:none}@media(max-height:150px){#c{transform:translate(20px,20px)}}@media(max-width:150px){#c{display:none}#p{display:inline}}@media(max-width:60px){#p{display:none}}'
  + '#v{display:none;width:calc(100% - 18px)}@media(min-width:150px) and (min-height:163px) and (max-height:172px),(min-width:150px) and (min-height:130px) and (max-height:142px){#v{display:inline}}</style>'
  + `<svg y="50" width="100%" height="100%"><g transform="translate(0 -50)"><svg x="100%" y="100%" overflow="visible"><g fill="none" stroke="${cor}" stroke-linecap="round">`
  + `${pontos('c', 10, 2.9, 150)}${pontos('p', 14, 4.6, 98)}</g></svg></g></svg><rect id="v" x="9" y="56" height="64" rx="${raio}" fill="${papel}"/></svg>`)}")`;
// Na Lista, a mesma malha uma vez só, apoiada na ponta direita da régua: cinco fileiras inteiras, sem os pontos de menos de 1,8 px, que em tela comum
// viram poeira. Em cada linha, ela parecia sujeira. Mais larga, encosta em "Mapa" na janela de 901 px.
const canto = (cor) => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg"><svg x="100%" y="100%" overflow="visible"><g fill="none" stroke="${cor}" stroke-linecap="round">${pontos('c', 10, 3.1, 66, 1.8)}</g></svg></svg>`)}") right 14px bottom 2px/64px 25px no-repeat`;
// A cor clareia até ficar a `alvo` do papel, para o olho.
const clarear = (cor, papel, alvo) => {
  let parte = 0.1;
  while (parte < 1 && distancia(misturar(papel, cor, parte), papel) < alvo) parte += 0.02;
  return misturar(papel, cor, Math.min(1, parte));
};

export const receita = ({ S, faixa, base }) => {
  const { fundo, padrao, tamanho } = base.coluna;
  const { borda, espessura, sombra, sombraMouse, raio, contorno } = base.cartao;
  // A mesma força em toda cor: cada faixa clareia até ficar à mesma distância do papel, para o olho. Pelo contraste, o amarelo pesaria mais.
  // A faixa sem cor vai mais longe: na distância das outras, o cinza dela se confunde com o pontilhado do fundo da página.
  const cor = faixa || S.text.color;
  const tinta = clarear(cor, fundo, viveza(cor) < 0.04 ? 0.32 : 0.24);
  const traco = legivel(borda, [base.area.fundo], 3);
  // O acento da maiúscula sobe acima da linha: com menos que isto, o da quarta linha do título aparece embaixo da terceira. Em px inteiros.
  const corpo = Math.round(base.titulo.tamanho * 2) / 2;
  return {
    // O degradê vazio na frente faz a prévia do painel reduzir a retícula a 40%, junto com a coluna.
    coluna: {
      padrao: `linear-gradient(transparent 0 0),${reticula(tinta, fundo, contorno ? 10 : raio)}${padrao === 'none' ? '' : `,${padrao}`}`,
      tamanho: `auto,100% 100%${padrao === 'none' ? '' : `,${tamanho}`}`,
    },
    nome: { tamanho: Math.min(28, base.nome.tamanho * 1.25), espaco: '.03em' }, // 20 px, contra 16 do título do cartão
    titulo: { altura: S.text.font === 'bangers' ? (corpo === 16 ? 25 : Math.ceil(corpo * 1.6)) / corpo : base.titulo.altura, espaco: S.text.font === 'bangers' ? '.03em' : 'normal' }, // a letra pesada e inclinada pede o respiro que o mapa lhe dá
    // Com o mouse, o balão se enche da cor da retícula, mais clara, e a caneta engrossa 1 px, no rabicho também: com 2, a ponta dele sai cortada.
    cartao: { fundoMouse: clarear(cor, base.cartao.fundo, 0.08), sombraMouse: sombra === 'none' && espessura ? `0 0 0 1px ${legivel(borda, [fundo], 3)}` : sombraMouse },
    lista: { regua: `${canto(clarear(traco, base.area.fundo, 0.32))},${regua(traco, 2)}` },
  };
};
