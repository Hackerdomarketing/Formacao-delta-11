// Corporativo, no quadro. A marca é a dupla de azuis do mapa: o marinho da ideia central no cabeçalho em bloco e o azul-claro dos passos
// na coluna e nas linhas da Lista. O cartão fica branco, sem sombra, com o contorno dos passos; o da coluna recua.
import { ler, misturar } from './pecas.js';

export const receita = ({ S, base }) => {
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá um bloco: aí vale a fórmula.
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const { on: comAzul, step: azulClaro, stepBd: contorno, stepFg: marinho } = S.types; // as cores dos passos no mapa
  const dados = misturar(S.text.muted, S.text.color, 0.18); // o cinza-azulado do mapa, mais firme: 6,2:1 no cartão. Mais que isso, o concluído deixa de recuar
  return {
    area: { texto: dados },
    coluna: { secundario: dados, ...(comAzul && { fundo: azulClaro, borda: misturar(azulClaro, contorno, 0.45) }) },
    // Sem `raio`, o bloco fica com o canto da ideia central (4): quase reto, lê-se como título da coluna, e não como mais um cartão.
    // É também o canto da coluna (13) menos o recuo (9).
    cabecalho: emBloco ? { fundo: S.root.bg, texto: S.root.fg, margem: 9 } : {},
    nome: { tamanho: base.nome.tamanho + 1 }, // 14 px, como o título do cartão; acompanha a letra e o tamanho que a pessoa puser
    cartao: comAzul ? { borda: contorno } : {},
    lista: comAzul ? { fundo: azulClaro, borda: contorno } : {}, // a linha é o passo do mapa
    dados: {
      fonte: 'inter', tamanho: 12.5, cor: dados, // a letra é estreita: em 12, a origem e as etiquetas, meio ponto menores, se apertam
      ...(comAzul && { etiqueta: azulClaro, etiquetaTexto: marinho }),
      ...(emBloco && { circulo: S.root.bg, circuloTexto: S.root.fg }), // dele sai também a cor do botão "Adicionar"
    },
  };
};
