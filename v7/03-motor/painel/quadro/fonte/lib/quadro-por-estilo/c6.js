// Floresta, no quadro (da Comunidade, sobre Selva). A marca é a forquilha: embaixo do nome corre o tronco, no verde-escuro da ideia central,
// e dele saem dois galhos mais finos, já na cor do cartão, que descem em curva até o primeiro deles, como os ramos no mapa. O nome fica
// direto no papel, sem bloco. O cartão é papel reciclado, um passo mais escuro que o branco, e liso: com fiapos desenhados, parecia sujo.
// Na Lista, o tronco corre reto embaixo dos nomes das colunas, e as linhas são a mesma folha.
import { avivar, claridade, contraste, ler, misturar, regua, viveza } from './pecas.js';

// Na prévia do painel o desenho sai com uns 95 px de largura e ainda é reduzido a 40%: ali o traço engrossa, para chegar à tela com 1 px.
const PREVIA = '<style>@media(max-width:150px){.t{stroke-width:2.6px}.g{stroke-width:3px}}</style>';
const svg = (largura, altura, traco) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${largura} ${altura}" preserveAspectRatio="none">${PREVIA}<g fill="none" stroke-linecap="round">${traco}</g></svg>`,
)}")`;
// As classes: t, o tronco; g, os galhos; r, o traço da recolhida, que tem 26 px e não pode cair na regra da prévia.
const risco = (classe, d, cor, px, mais = '') => `<path class="${classe}" vector-effect="non-scaling-stroke" d="${d}" stroke="${cor}" stroke-width="${px}"${mais}/>`;

export const receita = ({ S, cor, base }) => {
  const coluna = base.coluna.fundo;
  // A folha reciclada só existe sobre o cartão claro e sem cor; o que a pessoa escurecer ou colorir fica como ela pôs.
  const claro = claridade(base.area.fundo) > 0.7 && claridade(base.cartao.fundo) > 0.7 && viveza(base.cartao.fundo) < 0.05;
  const folha = claro ? misturar(base.cartao.fundo, base.area.fundo, 0.4) : base.cartao.fundo;
  // Sem forma, em círculo ou transparente, a ideia central não dá cor ao tronco: vale a divisória da fórmula. Com cor viva, a fórmula
  // enche o cabeçalho com ela, e o tronco sumiria por cima.
  const raiz = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const forquilha = raiz && !base.cabecalho.fundo;
  const tronco = avivar(S.root.bg, [coluna], 3);
  // O galho tem a cor do contorno do cartão em que entra. Com a linha de uma cor só (ajuste da pessoa), vale a dela, também no tracejado.
  const galho = S.line.mode === 'branch' ? avivar(cor, [coluna], 3) : avivar(base.cabecalho.linha, [coluna], 3);
  const tracejado = S.line.dash ? ' stroke-dasharray="5 4"' : '';
  const px = Math.min(4, Math.max(2, S.line.width));
  const fino = px - 1;
  // O pé do tronco fica sempre a 6 px do pé do cabeçalho, em pixel inteiro: pelo meio, a linha de 4 px saía borrada, com um ponto na emenda.
  const eixo = 4 - px / 2;
  // Os dois galhos, um sobre o outro, têm a grossura do tronco: o de cima segue o alto dele e o de baixo, o pé. Assim não há degrau na emenda.
  const [cima, baixo] = [eixo - (px - fino) / 2, eixo + (px - fino) / 2];
  // O verde passa à cor do cartão aos poucos, logo depois da ponta do tronco: de uma vez, parecia um corte; antes dela, a ponta vira um nó.
  const passagem = `<linearGradient id="v" gradientUnits="userSpaceOnUse" x1="70" x2="110" y1="0" y2="0"><stop stop-color="${tronco}"/><stop offset="1" stop-color="${galho}"/></linearGradient>`;
  const ramo = (d) => risco('g', d, 'url(#v)', fino, tracejado);
  // O galho longo começa a descer cedo, para passar com respiro embaixo do "⋯".
  const desenho = passagem + ramo(`M66 ${cima}H168C222 ${cima} 244 5 244 18`) + ramo(`M66 ${baixo}C102 ${baixo} 116 6 116 18`) + risco('t', `M${12 + px / 2} ${eixo}H67`, tronco, px);
  // O círculo é claro, como o do mapa. A sigla tem a cor da ideia central ou, se ela não se lê ali, a do texto.
  const circulo = (c) => misturar(folha, c, 0.25);
  const sigla = raiz && contraste(S.root.bg, circulo(S.root.bg)) >= 4.7 ? S.root.bg : S.text.color;
  return {
    coluna: { padrao: 'none' }, // os pontos do papel ficam no chão; atrás do nome e nos vãos, sujavam
    ...(forquilha && {
      cabecalho: {
        espessura: S.line.width / 1000, // some com a divisória, também quando a pessoa muda a grossura da linha
        sinal: {
          // Só na recolhida, que não tem cartão para os galhos: o tronco, com 26 px. Nas abertas, a conta dá zero.
          imagem: `${svg(26, px, risco('r', `M${px / 2} ${px / 2}H${26 - px / 2}`, tronco, px))} center calc(100% - 6px)/max(0px,calc(68px - 100%)) ${px}px no-repeat`,
          // De 10 px acima do pé do cabeçalho até o alto do cartão, na largura dele. Na prévia do painel o cabeçalho tem 20 px, e não 44:
          // ali o desenho é mais baixo, para o tronco cair numa fileira só de pixels, com respiro embaixo do risco que faz as vezes do nome.
          depois: { margem: 'auto 9px -8px 9px', altura: 'clamp(10.7px,100% - 26px,18px)', fundo: `${svg(262, 18, desenho)} 0 0/100% 100% no-repeat` },
        },
      },
    }),
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 15) / 13) }, // acima do título, como a ideia central no mapa
    cartao: { fundo: folha, ...(claro && { fundoMouse: base.cartao.fundo }) }, // com o mouse, a folha clareia até o branco do mapa
    dados: {
      fonte: 'work', tamanho: 12,
      ...(claro && { etiqueta: coluna, etiquetaTexto: misturar(S.text.color, folha, 0.2) }), // o verde-folha da caixa de resultado do mapa
      ...(claro && { circulo: circulo(sigla), circuloTexto: sigla }),
      ...(raiz && { botao: S.root.bg, botaoTexto: S.root.fg }),
    },
    lista: {
      fundo: folha, borda: misturar(folha, cor, 0.5),
      ...(raiz && { regua: regua(avivar(S.root.bg, [base.area.fundo], 3), fino) }), // de ponta a ponta da tela, a grossura do tronco pesaria
    },
  };
};
