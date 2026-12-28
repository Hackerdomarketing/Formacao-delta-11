// Semana zen, no quadro (da Comunidade, sobre Pastel suave). A marca é a fileira de pontos redondos embaixo do nome da coluna, os mesmos da
// página do mapa, que é de agenda. O nome vai na letra do mapa, sem negrito, sobre uma coluna de areia lisa: quem o destaca é o tamanho.
import { avivar, claridade, comAlfa, contraste, distancia, legivel, misturar, sobre, tom, viveza } from './pecas.js';

const MIUDAS = ['geist', 'inter', 'grotesk', 'work', 'nunito', 'mono', 'jet', 'serif', 'lora', 'patrick']; // as que se leem miúdas, nos dados
const escala = (agora, deFabrica) => Math.min(1.5, Math.max(0.8, agora / deFabrica));

/**
 * A fileira, no tamanho da linha do mapa. De fábrica, pontos de 3 px, um a cada 10: com 2 px, em tela comum, o ponto vira um quadradinho, e a
 * fileira, um tracejado. Tudo cai em pixel inteiro, e por isso os pontos saem iguais, também na prévia, que encolhe para 40%.
 */
function fileira(S) {
  const lado = Math.min(6, Math.max(2, Math.round((S.line.width * 3) / 2.5)));
  const passo = lado > 4 || S.line.dash ? 13 : 10; // nos 260 px da coluna cabem 26 ou 20 inteiros
  const antes = Math.floor((passo - lado) / 2);
  const ponto = (c) => `radial-gradient(circle at ${antes + lado / 2}px 50%,${c} ${lado / 2 - 0.4}px,transparent ${lado / 2 + 0.1}px)`;
  const traco = (c) => `linear-gradient(90deg,transparent 3px,${c} 3px 10px,transparent 10px)`;
  return S.line.dash ? { alto: Math.max(2, lado - 1), passo, antes: 3, sobra: 3, de: traco } : { alto: lado, passo, antes, sobra: passo - lado - antes, de: ponto };
}
/** A ponta que a pessoa pôs na linha do mapa, no lugar do último ponto. */
const PONTAS = {
  dot: (c) => `radial-gradient(circle closest-side,${c} 85%,transparent)`,
  arrow: (c) => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><path d="M0 0 8 4 0 8Z" fill="${c}"/></svg>`)}")`,
};

export const receita = ({ S, base }) => {
  const pagina = base.area.fundo; const cartao = base.cartao.fundo;
  const paginaClara = contraste(pagina, '#18181b') > contraste(pagina, '#ffffff');
  const tinta = sobre(S.text.color, pagina); const letraEscura = claridade(tinta) < 0.6;
  const areia = paginaClara ? tom(pagina, -0.03, viveza(pagina) < 0.05 ? 1.5 : 1.3) : base.coluna.fundo;
  const naAreia = legivel(tinta, [areia], 4.5);

  const f = fileira(S);
  const bloco = base.cabecalho.fundo; // a ideia central de cor viva que a pessoa pôs enche o cabeçalho
  // Com galhos coloridos, a fileira é da cor dos pontos da página, no tom que se vê na coluna. No cabeçalho cheio, ou se a malha some na página,
  // ela sai da letra. Se a linha tem uma cor só, ela é dessa cor.
  const malha = S.bg.patternColor ? sobre(S.bg.patternColor, pagina) : pagina;
  const daMalha = distancia(malha, pagina) >= 0.02 && tom(malha, 0, paginaClara && viveza(malha) < 0.05 ? 1.6 : 1);
  const corDosPontos = (chao, letra) => {
    if (S.line.mode !== 'branch') return legivel(sobre(base.cabecalho.linha, chao), [chao], 3.1);
    return daMalha && chao !== bloco ? avivar(daMalha, [chao], 3.1) : legivel(misturar(chao, letra, paginaClara ? 0.55 : 0.7), [chao], 3.1);
  };
  const pontos = corDosPontos(bloco || areia, bloco ? base.cabecalho.texto : naAreia);
  const ponta = PONTAS[S.line.tip]?.(pontos);
  const pe = bloco ? 4 : 0; // no cabeçalho cheio, a fileira sobe da beira
  // Começa embaixo da primeira letra do nome, a 21 px da beira, e só tem pontos inteiros. A prévia tem 90 px de largura: lá vale a segunda medida.
  const recuo = (px, naPrevia) => `min(${px}px,${(naPrevia / 0.9).toFixed(1)}%)`;
  const esquerda = 21 - f.antes;
  const direita = 280 - esquerda - f.passo * Math.floor((238 - (ponta ? 13 : 0) + f.antes + f.sobra) / f.passo);
  // Na Lista, do começo ao fim do texto. A página cobre o que sobra dos lados, sem partir o último ponto.
  const [inicio, fim] = [14 - f.antes, 14 - f.sobra];
  const cobre = (lugar, largura) => `linear-gradient(${pagina} 0 0) ${lugar} 100%/${largura} ${f.alto}px no-repeat`;

  const outraLetra = S.root.font !== 'nunito'; // a pessoa escolheu a da ideia central: o nome vai com ela
  const cheio = S.box.fill === 'solid' && !base.cartao.espessura; // com outra caixa, o cartão e a Lista são os dela
  const colorido = viveza(cartao) > 0.04;
  const naLinha = (parte) => misturar(misturar(pagina, '#ffffff', 0.6), cartao, parte);
  return {
    coluna: { fundo: areia, borda: misturar(areia, naAreia, paginaClara ? 0.14 : 0.2) },
    cabecalho: {
      espessura: S.line.width / 1000, // sem divisória: quem separa é a fileira, que acompanha a grossura da linha
      sinal: {
        ...(ponta && { antes: { margem: `auto ${recuo(direita - f.antes - 8, 10)} ${pe + (f.alto - 8) / 2}px auto`, largura: '8px', altura: '8px', fundo: `${ponta} center/8px 8px no-repeat` } }),
        depois: { margem: `auto ${recuo(direita, ponta ? 10 + f.passo : 10)} ${pe}px ${recuo(esquerda, 10)}`, altura: `${f.alto}px`, fundo: `${f.de(pontos)} 0 0/${f.passo}px ${f.alto}px repeat-x` },
      },
    },
    // 16 px, e não 17: ao lado do aviso de limite cabem 183 px, e "Aguardando aprovação" tem 187 no maior.
    nome: outraLetra ? { tamanho: Math.min(28, (base.nome.tamanho * 8) / 7) }
      : { fonte: S.text.font, peso: 400, tamanho: Math.min(28, (base.titulo.tamanho / escala(S.text.size, 14)) * escala(S.root.size, 17) * (8 / 7)) },
    titulo: { peso: S.text.weight, altura: 1.5 },
    // Parado, a sombra curta do mapa. Com o mouse, ela cresce na cor do cartão, e ele se levanta.
    ...(paginaClara && { cartao: { sombraMouse: `0 4px 12px ${comAlfa(misturar(cartao, '#000000', 0.45), 0.3)}` } }),
    dados: {
      ...(MIUDAS.includes(S.text.font) && { fonte: S.text.font }), ...(S.text.font === 'lora' && { tamanho: 12.5 }),
      cor: legivel(misturar(tinta, cartao, 0.25), [cartao], 4.7), // mais suave que o título, que é da mesma letra
      // A etiqueta é a mesma cor, mais clara; o alerta, quase branco, para não parecer outra etiqueta. Em cartão sem cor ou com letra clara, quem a faz é a fórmula.
      ...(colorido && letraEscura && { etiqueta: misturar(cartao, '#ffffff', 0.5), etiquetaTexto: tinta, alerta: misturar(cartao, '#ffffff', 0.85) }),
    },
    lista: {
      regua: `${cobre('0', `${inicio}px`)},${cobre('100%', `calc(${fim}px + mod(100% - ${inicio + fim}px,${f.passo}px))`)},${f.de(corDosPontos(pagina, legivel(tinta, [pagina], 4.5)))} ${inicio}px 100%/${f.passo}px ${f.alto}px repeat-x`,
      ...(cheio && { borda: 'transparent', ...(paginaClara && letraEscura && colorido && { fundo: naLinha(0.5), fundoMouse: naLinha(0.8) }) }), // com o mouse, mais da própria cor, e não mais escura
    },
  };
};
