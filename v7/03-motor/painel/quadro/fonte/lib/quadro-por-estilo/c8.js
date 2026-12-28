// Algodão doce, no quadro (da Comunidade, sobre Pastel suave). A marca é a cápsula do alto da coluna, que vai do rosa ao azul passando pelo
// lilás, os três primeiros galhos do mapa, sobre uma coluna branca. Na Lista, cada linha desfaz a sua cor no branco. O cartão fica liso:
// com degradê nele, a cor da coluna deixaria de ser uma só.
import { claridade, comAlfa, contraste, distancia, matiz, misturar, sobre, tom, viveza } from './pecas.js';

// Quanto da cor do cartão fica na cápsula. Com ela inteira, as pontas se confundem com o cartão rosa e com o azul, e a cápsula parece o primeiro deles.
const FORCA = 0.75;
const CENTRAL = '#3d3a4a'; // a ideia central de fábrica: com outra, a cor da pessoa toma o lugar da cápsula
/** De uma cor à outra na roda, pelo lado mais curto, em graus. */
const volta = (de, ate) => ((matiz(ate) - matiz(de) + 540) % 360) - 180;

export const receita = ({ S, n, cor, faixa, faixas, base }) => {
  const pagina = base.area.fundo;
  const paginaClara = contraste(pagina, '#18181b') > contraste(pagina, '#ffffff');
  const branco = misturar(pagina, '#ffffff', 0.92); // guarda um nada da página, e assim acompanha a que a pessoa puser
  const texto = sobre(S.text.color, pagina);
  const letraEscura = claridade(texto) < 0.6;
  const galho = (i) => sobre(S.palette[i % S.palette.length], '#ffffff');
  // A cor do galho até onde a letra se lê, como a fórmula faz nos cartões: a paleta forte da pessoa vira doce antes de entrar no degradê.
  const doce = (c) => { let x = c; for (let i = 0; i < 60 && contraste(texto, x) < 6; i++) x = tom(x, letraEscura ? 0.01 : -0.01); return x; };

  // O meio é o terceiro galho, se a cor dele fica entre as pontas; senão, a mistura delas, reavivada. Outra cor ali deixaria o degradê encardido.
  const [rosa, azul] = [doce(galho(0)), doce(galho(1))];
  const lugar = volta(rosa, galho(2)) / volta(rosa, azul);
  const mistura = misturar(rosa, azul, 0.5);
  const lilas = doce(lugar > 0.2 && lugar < 0.8 ? galho(2) : tom(mistura, 0, Math.min(2.5, (viveza(rosa) + viveza(azul)) / 2 / Math.max(0.001, viveza(mistura)))));
  const cheias = [rosa, lilas, azul];
  const paradas = cheias.map((c) => misturar(letraEscura ? '#ffffff' : '#000000', c, FORCA));
  // O fundo do bloco, atrás do degradê, é a parada em que o nome menos se lê.
  const pior = paradas.reduce((a, b) => (contraste(texto, b) < contraste(texto, a) ? b : a));
  const degrade = (cs) => `linear-gradient(90deg,${cs.join()})`;

  // A primeira coluna cinza é rosa, como o primeiro galho do mapa, menos quando outra, rosa ou vermelha, já fica com ele. As outras cinzas
  // seguem com a sua cor; a que ficaria também com o rosa leva o último galho.
  const cinza = (f) => viveza(f) < 0.04;
  const doRosa = (f) => !cinza(f) && volta(rosa, f) > -40 && volta(rosa, f) < 60;
  const troca = faixa && cinza(faixa) && !faixas?.some(doRosa)
    && (!faixas || faixas.findIndex(cinza) === n ? galho(0) : sobre(cor, '#ffffff') === galho(0) && galho(S.palette.length - 1));
  const daCaixa = S.box.fill === 'solid' && S.box.bgColor === 'branch'; // com outra caixa, o cartão e a Lista são os dela
  const cheio = daCaixa && troca ? doce(troca) : base.cartao.fundo;
  // O último galho é um salmão que, ao lado da coluna rosa, parece erro: com um pouco do quinto, vira pêssego e se separa dela.
  const salmao = daCaixa && distancia(cheio, doce(galho(S.palette.length - 1))) < 0.01 && distancia(cheio, rosa) < 0.06 && distancia(cheio, rosa) > 0.01;
  const cartao = salmao ? misturar(cheio, doce(galho(4)), 0.35) : cheio;
  const sumiria = !base.cartao.espessura && distancia(cartao, branco) < 0.03; // cartão branco da pessoa: a coluna volta a ser a da fórmula
  const fim = paginaClara ? branco : misturar('#ffffff', cartao, 0.3); // onde a cor da linha da Lista acaba

  const claro = daCaixa && letraEscura && contraste(texto, cartao) >= 4.5; // na página escura, a letra que a pessoa troca pode escurecer o cartão
  const clarinho = misturar(cartao, '#ffffff', 0.85);
  // Cinco paradas numa curva: com três, a cor caía depressa até o meio e deixava uma quina atrás do texto.
  const some = [[1, 0], [0.72, 20], [0.45, 40], [0.2, 65], [0, 100]].map(([a, onde]) => `${comAlfa(cartao, a)} ${onde}%`);

  // A cápsula não tem divisória: a grossura, o tracejado e a cor única da linha do mapa vão para o contorno da coluna, e a seta, para o pé dela.
  const deUmaCor = S.line.mode !== 'branch' && sobre(S.line.color, pagina);
  const branca = paginaClara && !sumiria;
  const contorno = {
    espessura: Math.min(2, Math.max(1, Math.round(S.line.width / 2.5))), traco: S.line.dash ? 'dashed' : 'solid',
    ...(deUmaCor && { borda: misturar(branca ? branco : base.coluna.fundo, deUmaCor, 0.5) }),
  };
  const central = sobre(S.root.bg, '#ffffff') !== CENTRAL;
  const corDaSeta = central ? base.cabecalho.fundo : misturar(paradas[0], paradas[1], 0.2); // sem bloco, a seta é a da fórmula
  const seta = S.line.tip === 'arrow' && corDaSeta && { depois: { margem: 'auto auto -5px 18px', largura: '12px', altura: '6px', fundo: corDaSeta, recorte: 'polygon(0 0,100% 0,50% 100%)' } };

  return {
    coluna: {
      ...(branca && { fundo: branco, borda: misturar(branco, lilas, Math.min(1, 0.072 / Math.max(0.001, viveza(lilas)))), secundario: misturar(texto, branco, 0.22) }),
      ...contorno,
    },
    cabecalho: central ? { margem: 9, raio: 18, ...(seta && { sinal: seta }) } : {
      fundo: pior, texto, secundario: misturar(texto, pior, 0.12), margem: 9, raio: 18, limite: letraEscura ? '#ffffff' : '#000000',
      sinal: { imagem: degrade(paradas), ...seta },
    },
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 16) / 13.5) }, // 16 px na letra do estilo, dois acima do título do cartão
    cartao: { ...((salmao || (daCaixa && troca)) && { fundo: cartao }), sombraMouse: `0 4px 12px ${comAlfa(misturar(cartao, texto, 0.45), 0.3)}` },
    dados: {
      fonte: 'nunito', tamanho: 12.5, cor: misturar(texto, cartao, 0.08),
      // O atraso e o "Bloqueado" vão na mesma pílula clara: soltos, o vermelho deles se perde no cartão rosa.
      ...(claro && { etiqueta: clarinho, etiquetaTexto: texto, alerta: clarinho }),
    },
    lista: {
      // A mesma cápsula, nos nomes das colunas.
      ...(!central ? { cabecalho: pior, cabecalhoTexto: texto, cabecalhoRaio: 16, cabecalhoImagem: degrade(paradas) }
        : base.cabecalho.fundo && { cabecalho: base.cabecalho.fundo, cabecalhoTexto: base.cabecalho.texto, cabecalhoRaio: 16 }),
      // A cor se desfaz em transparente, e não em branco, para o fundo do mouse aparecer por baixo.
      ...(claro && {
        fundo: fim, borda: misturar(fim, cartao, 0.8), fundoMouse: misturar(fim, cartao, 0.3), tinta: cartao,
        imagem: `${degrade(some)} no-repeat border-box`,
      }),
    },
  };
};
