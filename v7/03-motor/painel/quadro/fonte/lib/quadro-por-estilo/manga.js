// Mangá / HQ, no quadro: a pílula preta da ideia central no alto de cada coluna e o amarelo do "PASSO 1" nas etiquetas. O balão já vem da fórmula.
import { claridade, contraste, legivel, ler, misturar, regua } from './pecas.js';

// Uma pílula feita de degradês, que não deforma na largura: a cor, a altura e o recuo da esquerda, de cima e da direita.
const pilula = (cor, alto, x, y, d) => {
  const ponta = (lado) => `radial-gradient(circle,${cor} ${alto / 2 - 0.5}px,transparent ${alto / 2}px) ${lado} top ${y}px/${alto}px ${alto}px no-repeat border-box`;
  return [ponta(`left ${x}px`), ponta(`right ${d}px`), `linear-gradient(${cor} 0 0) left ${x + alto / 2}px top ${y}px/calc(100% - ${x + d + alto}px) ${alto}px no-repeat border-box`].join();
};

export const receita = ({ S, base }) => {
  const { fundo, borda, espessura, sombra, sombraMouse } = base.cartao;
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const selo = S.badge?.kind === 'stamp';
  // O selo do mapa é amarelo sobre qualquer fundo. Aqui ele é tinta impressa no cartão: leva um pouco da cor do papel.
  const amarelo = misturar('#ffe94a', fundo, 0.04);
  const traco = legivel(borda, [base.area.fundo], 3);
  // Os nomes das colunas da Lista ficam na caixa de destaque do mapa: amarela, contorno e sombra dura de 2 px. Só onde a letra lê nela.
  const naCaixa = selo && claridade(base.area.fundo) > 0.6 && contraste(base.area.texto, amarelo) >= 4.5;
  const caixa = [pilula(amarelo, 20, 2, 2, 4), pilula(traco, 24, 0, 0, 2), pilula(traco, 24, 2, 2, 0)].join();
  // O acento da maiúscula sobe acima da linha: com menos que isto, o da quarta linha do título aparece embaixo da terceira. Em px inteiros.
  const corpo = Math.round(base.titulo.tamanho * 2) / 2;
  return {
    cabecalho: emBloco ? { fundo: S.root.bg, texto: S.root.fg, margem: 9 } : {},
    nome: { tamanho: Math.min(28, base.nome.tamanho * 1.25) }, // 20 px, contra 16 do título do cartão
    titulo: { altura: S.text.font === 'bangers' ? (corpo === 16 ? 25 : Math.ceil(corpo * 1.6)) / corpo : base.titulo.altura, espaco: S.text.font === 'bangers' ? '.03em' : 'normal' }, // a letra pesada e inclinada pede o respiro que o mapa lhe dá
    // A sombra dura do destaque do mapa, só com o mouse: parada, ela é do Brutalista. A caixa em que a pessoa pôs sombra levanta como a fórmula faz.
    cartao: { sombraMouse: sombra === 'none' ? `3px 3px 0 ${legivel(borda, [base.coluna.fundo], 3)}` : sombraMouse },
    dados: selo ? { etiqueta: amarelo, etiquetaTexto: legivel(base.titulo.cor, [amarelo], 12) } : {},
    lista: { regua: naCaixa ? caixa : regua(traco, Math.max(1, Math.floor(espessura))) },
    // Na prévia do painel, uma etiqueta amarela em cada cartãozinho.
    sinal: selo ? { ...base.sinal, previa: { ...base.sinal.previa, imagem: `linear-gradient(${amarelo} 0 0) right 2px center/5px 3px no-repeat` } } : base.sinal,
  };
};
