// Sketchnote, no quadro. A marca é a cor cheia com o contorno preto da caneta fora do lugar: nos cartões, na cor do galho, e no
// cabeçalho, que é o balão rosa da ideia central. Tudo em maiúsculas estreitas, como no mapa, sobre papel claro.
import { claridade, comAlfa, contraste, ler, misturar, tom } from './pecas.js';

// Um traço de caneta numa folha de `l` por `a`, que estica com o lugar sem engrossar. `nota` é uma escolha da pessoa que não muda o desenho,
// mas também não pode tirá-lo: a base refaz o sinal do cabeçalho quando a cor da ideia central muda e ele não.
const caneta = (d, cor, px, { onde = '0 0/100% 100%', folha: [l, a] = [100, 100], vira: [x, y] = [1, 1], nota = '' } = {}) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${l} ${a}" preserveAspectRatio="none"><desc>${nota}</desc><path d="${d}" transform="matrix(${x} 0 0 ${y} ${x < 0 ? l : 0} ${y < 0 ? a : 0})" fill="none" stroke="${cor}" stroke-width="${px}" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>`,
)}") ${onde} no-repeat`;

// O contorno em volta da caixa: `x` e `y` são onde o canto acaba. A ponta do traço passa do começo e deita para dentro, como no mapa.
const caixa = (x, y) => `M${x + 1} 3.4C${x * 0.7} 3 1.3 ${y * 0.36} 1.1 ${y}C.7 38 1.4 64 1 ${100 - y}C1 ${100 - y * 0.4} ${x * 0.36} 98.2 ${x} 98.2C34 99 64 97.4 ${100 - x} 98.2C${100 - x * 0.4} 98.2 99 ${100 - y * 0.4} 99 ${100 - y}C99.4 64 98.7 38 99.1 ${y}C99.2 ${y * 0.36} ${100 - x * 0.32} 1.8 ${100 - x} 1.8C67 2.6 34 1 ${x - 0.5} 1.6`;
// O balão da ideia central, achatado na altura do cabeçalho.
const BALAO = 'M8.5 2.2C36 1 66 2.6 92 1.8C97 2 99.2 20 99 49C98.8 80 96.6 97.6 91.4 98C64 97 34 99 7.6 98C3 97.4 .9 80 1 50C1.1 20 3.4 3.4 10 3.6';
// Para baixo e para a direita da cor. No cabeçalho desce menos: o balão não encosta no primeiro cartão.
const NO_CARTAO = '1px -4px -4px 0px';
const NO_CABECALHO = '1px -4px -2px 0px';

// Na Lista, o mesmo desencontro por dentro da linha. O contorno vem em oito partes, para o canto de `l` px não esticar com a largura.
const contornoDaLinha = (cor, px, l) => {
  const meio = `calc(100% - ${2 * l}px)`;
  return [
    ['M3.4 10C3.4 5.6 5 4 10 3.8', `0 0/${l}px ${l}px`, [10, 10]],
    ['M1.2 10C1.2 5 3 3.2 10 3', `100% 0/${l}px ${l}px`, [10, 10], [-1, 1]],
    ['M1.4 10C1.4 4 3 1.6 10 1.4', `100% 100%/${l}px ${l}px`, [10, 10], [-1, -1]],
    ['M3.2 10C3.2 4 5 1.4 10 1.2', `0 100%/${l}px ${l}px`, [10, 10], [1, -1]],
    ['M0 3.8C30 2.6 66 4.2 100 3', `${l}px 0/${meio} ${l}px`, [100, 10]],
    ['M0 1.2C34 2.4 64 1 100 1.4', `${l}px 100%/${meio} ${l}px`, [100, 10], [1, -1]],
    ['M3.4 0C3 34 3.6 66 3.2 100', `0 ${l}px/${l}px ${meio}`, [10, 100]],
    ['M1.2 0C1.6 34 1 66 1.4 100', `100% ${l}px/${l}px ${meio}`, [10, 100], [-1, 1]],
  ].map(([d, onde, folha, vira]) => caneta(d, cor, px, { onde, folha, vira })).join(',');
};
// A cor da linha para 4 px antes da direita e de baixo, com os quatro cantos redondos. Ela deixa passar parte da página, porque é por aí
// que o mouse aparece na linha; a tinta sai mais forte na mesma medida, e o que se vê é `cor`.
const PASSA = 0.45;
const corDaLinha = (cor, pagina, raio) => {
  const [c, f] = [ler(cor), ler(pagina)];
  const tinta = [0, 1, 2].map((i) => Math.round(255 * Math.min(1, Math.max(0, (c[i] - f[i] * PASSA) / (1 - PASSA)))).toString(16).padStart(2, '0')).join('');
  return `url("data:image/svg+xml,${encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%"><rect width="100%" height="100%" rx="${raio}" fill="#${tinta}" fill-opacity="${1 - PASSA}"/></svg>`,
  )}") 0 0/calc(100% - 4px) calc(100% - 4px) no-repeat`;
};

export const receita = ({ S, base, n }) => {
  const px = Math.min(3, Math.max(1, S.box.border));
  const tinta = base.cartao.borda; // a cor de contorno que a pessoa escolheu, a preta de fábrica
  const pagina = base.area.fundo;
  const letraEscura = claridade(S.text.color) < 0.6;
  let cor = base.cartao.fundo;
  // Com letra clara, a cor escurece até a letra que a pessoa escolheu se ler sobre ela, em todas as colunas.
  for (let i = 0; !letraEscura && i < 60 && contraste(S.text.color, cor) < 6; i++) cor = tom(cor, -0.01);

  // Sem forma, em círculo ou sem cor, a ideia central não dá um balão: o cabeçalho é o da fórmula.
  const comBalao = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const oval = S.root.shape === 'oval'; // só o balão tem o contorno solto; em caixa ou pílula, a ideia central é lisa no mapa
  const desenhado = S.box.fill === 'sketch'; // com outra caixa, o cartão e a Lista são os dela
  const raio = Math.min(22, Math.max(9, S.box.radius));
  const k = raio / 9;
  const canto = Math.min(12, raio);
  // Enquanto a letra do estilo não carrega, vale a reserva do aparelho, mais alta: em maiúsculas, com menos de 1,3 a quarta linha do título passa
  // do corte. Em px inteiros, para a altura do cartão não cortar o pé do contorno.
  const corpo = Math.round(base.titulo.tamanho * 2) / 2;
  const linha = Math.ceil(corpo * Math.max(1.3, base.titulo.altura));
  const folha = letraEscura ? misturar(pagina, '#ffffff', 0.85) : pagina; // na Lista, a cor do cartão mais suave
  // A letra que só se lê na cor, e não na página, pede a linha cheia: ali o contorno anda por dentro dela.
  const soNaCor = contraste(S.text.color, pagina) < 4.5;

  const naLinha = misturar(folha, cor, 0.7); // a cor que se vê na linha da Lista

  return {
    ...(claridade(pagina) > 0.6 && { coluna: { fundo: misturar(pagina, '#ffffff', 0.45) } }),
    ...(comBalao && {
      cabecalho: {
        fundo: S.root.bg, texto: S.root.fg, margem: 9,
        // A emenda troca de lado de uma coluna para a outra.
        ...(oval && { sinal: { depois: { margem: NO_CABECALHO, fundo: caneta(BALAO, S.box.borderColor === 'branch' ? S.root.fg : tinta, px, { vira: [n % 2 ? -1 : 1, 1], nota: S.root.bg }) } } }),
      },
    }),
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 23) / 21) }, // a ideia central manda: 23 px, contra os 21 do título
    titulo: S.text.caps ? { caixa: 'uppercase', espaco: '.02em', altura: linha / corpo } : {},
    dados: {
      fonte: 'patrick', tamanho: 13, // a letra das tags e do autor na ideia central
      ...(desenhado && { cor: misturar(misturar(S.text.muted, S.text.color, 0.75), cor, 0.1) }),
      ...(desenhado && letraEscura && { etiqueta: comAlfa(misturar(cor, '#ffffff', 0.94), 0.58) }), // papel colado
    },
    ...(desenhado && {
      cartao: { ...(!letraEscura && { fundo: cor }), fundoMouse: letraEscura ? misturar(cor, '#ffffff', 0.18) : misturar(cor, '#000000', 0.15) },
      lista: {
        fundo: soNaCor ? cor : pagina, borda: soNaCor ? cor : pagina,
        imagem: [contornoDaLinha(tinta, Math.min(2, px * 0.8), canto + 1), !soNaCor && corDaLinha(naLinha, pagina, canto - 1)].filter(Boolean).join(','),
        ...(!soNaCor && { tinta: naLinha }), // para a base medir os dados e a bolinha contra ela, e não contra a página
      },
      sinal: {
        depois: { margem: NO_CARTAO, alterna: true, fundo: caneta(caixa(2 + 3 * k, 2 + 10 * k), tinta, px) },
        folga: [3, 3],
        tintas: [cor],
        previa: { sombra: `1.5px 1.5px 0 -.5px ${cor},1.5px 1.5px 0 .5px ${tinta}` },
      },
    }),
  };
};
