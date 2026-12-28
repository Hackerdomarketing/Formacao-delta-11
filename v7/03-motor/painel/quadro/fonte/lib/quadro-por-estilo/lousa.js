// Quadro negro, no quadro. A marca é o giz branco: a mancha macia que o apagador deixa no cartão, sem contorno, e o tracejado à mão das
// linhas do mapa embaixo do nome da coluna.
import { comAlfa, contraste, legivel, ler, misturar } from './pecas.js';

// `nota` são as escolhas da pessoa que não mudam o desenho, mas também não podem tirá-lo: a base tira o que ficou igual ao de fábrica.
const svg = (l, a, miolo, nota) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${l}" height="${a}" viewBox="0 0 ${l} ${a}" preserveAspectRatio="none"><desc>${nota}</desc>${miolo}</svg>`,
)}")`;

// O pó espalhado numa folha de `l` por `a`: largo, macio, sem ponto nem risco. Deitado, parece madeira; por isso `giro`.
const po = (l, a, { cor, forca, grao, giro, nota }) => {
  const [r, g, b] = ler(cor) || [1, 1, 1];
  return svg(l, a, `<filter id="p" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency="${grao}" numOctaves="3" seed="8"/><feColorMatrix values="0 0 0 0 ${r} 0 0 0 0 ${g} 0 0 0 0 ${b} ${forca} 0 0 0 ${-forca * 0.36}"/></filter><rect x="${-l / 2}" y="${-a / 2}" width="${l * 2}" height="${a * 2}" transform="rotate(${giro} ${l / 2} ${a / 2})" filter="url(#p)"/>`, nota);
};

// A linha das ligações do mapa, na largura dos cartões. Começa e termina com um traço inteiro, em qualquer espessura; com a ponta que a
// pessoa escolher, desce até ela.
const LARGURA = 262;
const tracos = (px) => 2 * Math.round(21 - 3 * px) - 1; // os cheios e os vazios: linha mais grossa, traços mais compridos
const linhaAMao = (cor, px, { dash, tip }, nota) => {
  const traco = 100 / tracos(px);
  return `${svg(LARGURA, 8, `<path d="M2 6C34 4.6 70 7 118 5.6S206 4 260 ${tip === 'none' ? 6 : 7}" fill="none" stroke="${cor}" stroke-width="${px}" stroke-linecap="round" pathLength="100"${dash ? ` stroke-dasharray="${traco}"` : ''}/>`, nota)} 50% 100%/${LARGURA}px 8px no-repeat`;
};

// A mesma linha embaixo dos nomes das colunas da Lista, com os traços do mesmo tamanho na janela de computador; em outra largura, ela estica.
const NA_LISTA = 1372;
const reguaAMao = (cor, px, { dash }, nota) => {
  const traco = 100 / (2 * Math.round((tracos(px) * NA_LISTA) / LARGURA / 2) + 1);
  return `${svg(NA_LISTA, 8, `<path d="M2 4.8C180 2.8 360 6.6 620 4.6S1080 2.8 1370 4.8" fill="none" stroke="${cor}" stroke-width="${px}" stroke-linecap="round" pathLength="100"${dash ? ` stroke-dasharray="${traco}"` : ''}/>`, nota)} 50% 100%/calc(100% - 28px) 8px no-repeat`;
};

// Os dados são escritos à mão enquanto o título também é; com letra de imprensa escolhida pela pessoa, valem os da fórmula.
const DE_MAO = ['caveat', 'kalam', 'patrick', 'amatic', 'marker', 'quill'];

export const receita = ({ S, base }) => {
  const giz = S.text.color;
  const nota = [...S.palette, S.root.bg, S.root.shape, S.box.fill, S.line.color].join(' ');
  // A caixa que a pessoa escolheu vale como ela é. Se tem desenho próprio (balão, rabisco, marca-texto), a mancha sai.
  const semCaixa = S.box.fill === 'none';
  const comPo = semCaixa || S.box.fill === 'solid' || S.box.fill === 'outline';
  const cartao = semCaixa ? misturar(base.area.fundo, giz, 0.03) : base.cartao.fundo;
  // A linha aparece sempre: na coluna, na Lista e no fundo que o cabeçalho ganha quando a pessoa pinta a ideia central.
  const { fundo: chao, linha } = base.cabecalho;
  // Onde o giz some, no fundo ou no cartão claro que a pessoa puser, título e nome viram carvão, e não o cinza no limite da leitura; a linha
  // da Lista, que sairia da cor do fundo, escurece com eles.
  const carvao = (cor, fundo) => (contraste(cor, fundo) < 3 ? legivel(cor, [fundo], 8) : null);
  const tinta = carvao(giz, cartao);
  const tintaDoNome = carvao(S.root.fg, chao || base.coluna.fundo);
  const naLista = misturar(cartao, tinta || giz, tinta ? 0.05 : 0.03);
  const raio = Math.min(22, Math.max(9, S.box.radius || 11));
  // A Caveat tem as minúsculas baixas: pede mais corpo que as outras letras. Trocada a letra, valem as medidas da nova.
  const nomeCaveat = base.nome.fonte === 'caveat';
  const tituloCaveat = base.titulo.fonte === 'caveat';
  // No tamanho em que a tela o mostra (até 28, de meio em meio px), a linha cai em px inteiro. Com menos de 1,25, sem a Caveat, o acento da
  // quarta linha aparecia embaixo da terceira.
  const corpo = Math.min(28, Math.round((base.titulo.tamanho * 20) / 9) / 2);
  return {
    coluna: { padrao: 'none', ...(tintaDoNome && !chao && { texto: tintaDoNome }) },
    cabecalho: {
      ...(tintaDoNome && { texto: tintaDoNome }),
      espessura: S.line.width / 1000, // some da tela, mas acompanha a linha da pessoa: quem a desenha é `sinal`
      sinal: { imagem: linhaAMao(legivel(linha, [chao || base.coluna.fundo], 3), base.cabecalho.espessura, S.line, nota) },
    },
    nome: nomeCaveat ? { tamanho: (base.nome.tamanho * 4) / 3 } : {},
    cartao: { raio, ...(semCaixa && { fundo: cartao, fundoMouse: misturar(cartao, giz, 0.09) }) },
    titulo: { ...(tinta && { cor: tinta }), ...(tituloCaveat && { tamanho: corpo, altura: Math.ceil(corpo * 1.25) / corpo }) },
    dados: { cor: misturar(giz, cartao, 0.18), ...(DE_MAO.includes(S.text.font) && { fonte: 'patrick', tamanho: 13 }) },
    lista: {
      regua: reguaAMao(legivel(linha, [base.area.fundo], 3), base.cabecalho.espessura, S.line, nota),
      // Sem contorno, como o cartão. Mais clara que isto, a base desbota o rosa do atraso.
      ...(semCaixa && { fundo: naLista, borda: naLista }),
      ...(comPo && { imagem: `${po(1400, 360, { cor: giz, forca: 0.16, grao: '.003 .014', giro: 0, nota })} 0 0/max(1400px,100%) 360px` }),
    },
    ...(comPo && {
      sinal: {
        // em `depois`, que a base enfraquece no cartão concluído
        depois: { fundo: `${po(480, 360, { cor: giz, forca: 0.24, grao: '.005 .016', giro: -24, nota })} 50% 100%/480px 360px`, raio: `${raio}px`, alterna: true },
        tintas: [misturar(cartao, giz, 0.08)], // a parte mais clara da mancha
        previa: { imagem: `radial-gradient(ellipse 60% 90% at 72% 30%,${comAlfa(giz, 0.2)},transparent)` },
      },
    }),
  };
};
