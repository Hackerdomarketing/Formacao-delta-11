// Reunião sóbria, no quadro (da Comunidade, sobre Corporativo). A marca é o galho do mapa, que corre deitado e dobra para cair na caixa: aqui ele
// sai de baixo do nome da coluna e cai no primeiro cartão. O azul-noite da ideia central aparece uma vez só, na placa com os nomes das colunas da
// Lista, e no círculo do responsável. A coluna tem a cor da página, como no mapa, e o cartão é a caixa branca dele.
import { avivar, claridade, comAlfa, contraste, ler, misturar, regua, sobre, viveza } from './pecas.js';

// A dobra, na forma de linha do mapa, numa folha de 262 por 16: a largura dos cartões e, na altura, até a borda do primeiro. Vai de onde começa
// o texto dele (12) a onde acaba (250). Outra forma de linha que a pessoa escolha fica com a régua da fórmula.
const CURVA = 'M12 1.75H128C206 1.75 250 2.5 250 16';
const DOBRA = { curve: CURVA, arc: CURVA, s: CURVA, round: 'M12 1.75H238Q250 1.75 250 13.75V16', ortho: 'M12 1.75H250V16' };

export const receita = ({ S, base }) => {
  const papel = base.area.fundo;
  const folha = base.cartao.fundo;
  const linha = avivar(base.cabecalho.linha, [papel], 3); // o cinza-azulado da linha do mapa, mais escuro ou mais claro só até aparecer no fundo, também no que a pessoa puser
  const e = base.cabecalho.espessura;
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá uma placa.
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  // Na Lista ela pede também um fundo que não seja da mesma cor: sem isso os nomes ficariam soltos, e entra a régua.
  const comPlaca = emBloco && contraste(sobre(S.root.bg, papel), papel) >= 1.5;
  const comGalho = DOBRA[S.line.shape] && S.line.tip === 'none' && !base.cabecalho.fundo;
  // Na prévia do painel tudo vai a 40%: ali a linha engrossa, senão some, e recua para começar junto com o risco do nome.
  const galho = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 262 16" preserveAspectRatio="none"><style>@media(max-width:150px){path{stroke-width:${2 * e}px;transform:translateX(-7px)}}</style>`
    + `<path d="${DOBRA[S.line.shape]}" fill="none" stroke="${linha}" stroke-width="${e}" vector-effect="non-scaling-stroke"${S.line.dash ? ' stroke-dasharray="6 4"' : ''}/></svg>`;
  const dados = misturar(S.text.muted, S.text.color, 0.18); // o cinza-azulado do mapa, mais firme: 6,2:1 no cartão
  return {
    area: { texto: dados },
    coluna: { fundo: papel, borda: misturar(papel, S.box.borderColor, 0.6), secundario: dados },
    cabecalho: comGalho ? {
      espessura: S.line.width / 1000, // a régua da fórmula some; não é 0 para seguir a grossura que a pessoa puser
      // Na prévia o cabeçalho tem 20 px, e não 44: a dobra fica mais baixa, para não passar pelo risco que faz as vezes do nome.
      sinal: { depois: { margem: 'auto 9px -8px 9px', altura: 'clamp(11px,100% - 28px,16px)', fundo: `url("data:image/svg+xml,${encodeURIComponent(galho)}") 0 0/100% 100% no-repeat` } },
    } : {},
    nome: { tamanho: base.nome.tamanho + 2 }, // 15 px, acima do título do cartão, como a ideia central no mapa
    // Com o mouse o cartão continua branco e sobe: qualquer cor o levaria para a da página. No fundo escuro, a sombra é a da fórmula.
    cartao: { fundoMouse: folha, ...(claridade(papel) > 0.6 && { sombraMouse: `0 6px 16px ${comAlfa(S.root.bg, 0.14)}` }) },
    dados: {
      fonte: 'inter', tamanho: 12.5, cor: dados,
      // Do cinza do texto, e não da linha: a linha laranja da pessoa deixaria as etiquetas rosadas, perto do vermelho do atraso.
      ...(viveza(folha) < 0.05 && { etiqueta: misturar(folha, S.text.muted, 0.13), etiquetaTexto: misturar(S.text.muted, S.text.color, 0.6) }), // no cartão cheio de cor, ela sumiria
      ...(emBloco && { circulo: S.root.bg, circuloTexto: S.root.fg }), // dele sai também a cor do botão "Adicionar"
    },
    lista: {
      fundoMouse: misturar(folha, S.text.muted, 0.15), // separa-se do branco da linha e do fundo da página; do cinza do texto, como as etiquetas, e não do contorno, que a pessoa pode pôr laranja
      // A placa tem o canto das linhas logo abaixo (de 9 a 12 px), ou o da ideia central, se for mais redondo.
      ...(comPlaca ? { cabecalho: S.root.bg, cabecalhoTexto: S.root.fg, cabecalhoRaio: Math.max(9, Math.min(12, S.box.radius), S.root.radius) } : { regua: regua(linha, e) }),
    },
  };
};
