// Selva, no quadro. A marca é a pílula verde-escura da ideia central, solta no alto de cada coluna, com a sombra macia do mapa e um toco
// de galho que desce dela até o primeiro cartão. Cartão e coluna ficam lisos. Na Lista, a mesma pílula leva os nomes das colunas, e cada
// linha tem um galhinho reto à esquerda, como a barra da caixa de resultado do mapa, e um contorno fraco.
import { avivar, claridade, comAlfa, contraste, ler, misturar, regua } from './pecas.js';

export const receita = ({ S, cor, base }) => {
  const papel = base.cartao.fundo;
  // Sem forma, em círculo ou transparente, a ideia central não é uma pílula: vale o cabeçalho da fórmula, sem o galho que sairia dela.
  const pilula = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const galho = S.line.mode === 'branch' ? cor : base.cabecalho.linha;
  const px = Math.min(4, Math.max(2, S.line.width));
  // A sombra é da cor do texto; se a pessoa clarear o texto, ela viraria um brilho, e aí é preta.
  const sombra = claridade(S.text.color) < 0.6 ? comAlfa(S.text.color, 0.22) : 'rgba(0,0,0,.4)';
  const sombraDaPilula = `0 3px 8px ${sombra}`;
  // A etiqueta leva a cor do galho, como as caixas de apoio do mapa. Numa paleta clara demais, leva mais dela, até aparecer no cartão.
  let parte = 0.16;
  while (parte < 0.7 && contraste(misturar(papel, cor, parte), papel) < 1.15) parte += 0.06;
  return {
    ...(pilula && {
      cabecalho: {
        fundo: S.root.bg, texto: S.root.fg, margem: 9, limite: papel,
        sinal: {
          antes: { margem: `auto auto -8px calc(50% - ${px / 2}px)`, largura: `${px}px`, altura: '8px', fundo: galho },
          depois: { margem: '0', raio: `${base.cabecalho.raio}px`, sombra: sombraDaPilula },
        },
      },
    }),
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 15) / 13) },
    cartao: { sombraMouse: `0 4px 12px ${sombra}` },
    dados: { fonte: 'work', tamanho: 12, etiqueta: misturar(papel, cor, parte), etiquetaTexto: misturar(S.text.color, papel, 0.2) },
    lista: {
      borda: misturar(papel, cor, 0.5), imagem: `linear-gradient(${cor} 0 0) 4px 50%/3px calc(100% - 20px) no-repeat`,
      // A régua só aparece se a ideia central ficar quase da cor do fundo, onde a base não faz a pílula.
      ...(pilula && { cabecalho: S.root.bg, cabecalhoTexto: S.root.fg, cabecalhoSombra: sombraDaPilula, regua: regua(avivar(S.root.bg, [base.area.fundo], 3), 2) }),
    },
  };
};
