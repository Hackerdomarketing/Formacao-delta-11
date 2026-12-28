// Vaporwave, no quadro (da Comunidade, sobre Neon). A marca é o horizonte ao anoitecer: três fios separados, ciano, lilás e rosa, no pé do
// cabeçalho e sob os nomes das colunas da Lista. O cartão é um bloco roxo sem contorno, com a cor da coluna só numa luz no pé; em volta da
// coluna, a névoa rosa da ideia central. Nada de luz na faixa nem de halo em volta do cartão: isso é do Neon.
import { avivar, claridade, comAlfa, contraste, distancia, legivel, matiz, misturar, sobre, tom, viveza } from './pecas.js';
import { STYLES } from '../styles.js';

const NEON = STYLES.neon; // de onde o Vaporwave parte: o que difere daqui, na caixa e nas letras, é escolha da pessoa

export const receita = ({ S, cor, faixa, faixas, base }) => {
  const pagina = base.area.fundo;
  // Num tom médio, só o branco ou só o preto se lê, e a cor de letra que a pessoa escolheu sumiria. Aí a coluna fica com o tom da fórmula, e o
  // cartão desce em vez de subir. De fábrica há folga de sobra.
  const temFolga = (f) => Math.max(contraste(f, '#ffffff'), contraste(f, '#000000')) >= 6;
  const coluna = temFolga(pagina) ? pagina : base.coluna.fundo;
  const ceu = base.cabecalho.fundo || coluna; // a ideia central que a pessoa encheu de cor é o fundo dos fios
  const galho = (i, fundo) => avivar(sobre(S.palette[i % S.palette.length], fundo), [fundo], 3.1); // só muda de tom em fundo claro da pessoa
  const rosa = galho(0, pagina);
  const forca = Math.min(1.4, Math.max(1, 0.15 / viveza(pagina))); // o fundo já vivo que a pessoa puser não fica ainda mais vivo
  const acima = tom(pagina, 0.11, forca);
  const noite = !temFolga(acima) ? tom(coluna, -0.11, forca) : distancia(acima, coluna) < 0.03 ? tom(coluna, -0.05, forca) : acima; // em branco não há mais claro: ele escurece um pouco
  // O roxo daqui é da caixa de fábrica. A cor que a pessoa dá à caixa fica no cartão e na Lista, também quando ela muda o fundo junto.
  const roxo = S.box.bgColor === NEON.box.bgColor;
  // A letra de fábrica, clara, em página clara viraria um cinza que mal se lê: passa para o lado certo, com o tom da página. A que a pessoa
  // escolheu guarda a cor dela, e anda só até se ler.
  const letra = (c, fundo, daqui) => { const s = sobre(c, fundo); return contraste(s, fundo) >= 4.7 ? s : c !== daqui ? legivel(s, [fundo], 4.7) : misturar(fundo, claridade(fundo) < 0.6 ? '#ffffff' : '#000000', 0.8); };
  const texto = letra(S.text.color, noite, NEON.text.color);

  // A coluna cinza é sempre da primeira cor da paleta, a da malha. Se outra coluna, rosa ou vermelha, já fica com ela, é lavanda, a da letra.
  const doRosa = (f) => { const d = ((matiz(f) - matiz(rosa) + 540) % 360) - 180; return viveza(f) >= 0.04 && d > -40 && d < 60; };
  const cinza = faixa && viveza(faixa) < 0.04 && (faixas?.some(doRosa) ? misturar(texto, noite, 0.25) : S.palette[0]);
  const doPe = S.box.borderColor !== 'branch' ? base.cartao.borda : cinza || cor;
  // A luz corre na beira, entre o cartão e a coluna. Na caixa da pessoa, basta que se veja contra um dos dois para guardar a cor dela.
  const seVe = !roxo && [base.cartao.fundo, coluna].some((f) => contraste(sobre(doPe, f), f) >= 3.1);
  const luz = seVe ? sobre(doPe, coluna) : avivar(sobre(doPe, roxo ? noite : base.cartao.fundo), [roxo ? noite : base.cartao.fundo], 3.1);

  // De cima para baixo: 1, 1 e 2 px, com 2 de vão. Com 1 só, o lilás e o rosa viram uma faixa em tela comum. `recuo` é o que sobra dos dois lados, somado.
  const fio = (c, px, y, recuo) => `linear-gradient(${c} 0 0) center bottom ${y}px/calc(100% - ${recuo}px) ${px}px no-repeat`;
  const horizonte = (fundo, recuo) => [fio(galho(1, fundo), 1, 7, recuo), fio(galho(3, fundo), 1, 4, recuo), fio(galho(0, fundo), 2, 0, recuo)].join();

  const daCaixa = S.box.fill === 'outline'; // com outra caixa, o cartão e a Lista são os dela
  const brilha = S.box.shadow === 'glow'; // sem o brilho, fica só o risco no pé
  // A tinta faz a base enfraquecer a luz do concluído. A luz acaba antes das letras: se o cartão não é o roxo daqui, a tinta vai transparente,
  // e o texto se lê só contra a cor que está ali.
  const tinta = roxo && distancia(base.cartao.fundo, noite) < 0.12 ? misturar(noite, luz, 0.06) : comAlfa(luz, 0);
  const pe = (px) => `linear-gradient(0deg,${luz} ${px}px,transparent ${px}px)`;
  return {
    coluna: {
      fundo: coluna, texto: letra(S.root.fg, coluna, NEON.root.fg), borda: misturar(coluna, rosa, 0.5), secundario: misturar(texto, coluna, 0.34),
      ...(brilha && { sombra: `0 0 6px ${comAlfa(rosa, 0.5)},0 0 16px ${comAlfa(rosa, 0.3)}` }),
    },
    cabecalho: { espessura: 0, texto: letra(S.root.fg, ceu, NEON.root.fg), sinal: { imagem: horizonte(ceu, 18) } },
    nome: { tamanho: base.nome.tamanho + 3 }, // 16 px, acima do título; acompanha a letra e o tamanho que a pessoa puser
    dados: {
      fonte: 'grotesk', tamanho: 12,
      ...(daCaixa && roxo && { cor: misturar(texto, noite, 0.26), etiqueta: comAlfa(texto, 0.12), etiquetaTexto: misturar(texto, noite, 0.2) }),
    },
    lista: {
      regua: horizonte(pagina, 28),
      ...(daCaixa && roxo && { fundo: noite, borda: noite }),
      ...(daCaixa && { imagem: `linear-gradient(0deg,${comAlfa(luz, 0.8)} 2px,${brilha ? `${comAlfa(luz, 0.3)} 2px,transparent 8px` : 'transparent 2px'}) no-repeat border-box` }),
    },
    ...(daCaixa && {
      ...(roxo && { titulo: { cor: texto } }),
      cartao: {
        ...(roxo && { fundo: noite, fundoMouse: tom(noite, 0.045, 1.15) }), espessura: 0, sombra: 'none', concluido: 0.6,
        ...(brilha && { sombraMouse: `0 8px 14px -5px ${comAlfa(luz, 0.6)}` }),
      },
      sinal: {
        // A luz acaba 11 px acima do pé, antes das letras e do círculo. Na linha da Lista, mais fraca e a 8 px.
        imagem: brilha ? `linear-gradient(0deg,${luz} 2px,${comAlfa(luz, 0.42)} 2px,${comAlfa(luz, 0.12)} 7px,transparent 11px)` : pe(2),
        tintas: [tinta],
        previa: { imagem: pe(1.5), sombra: 'none' },
      },
    }),
  };
};
