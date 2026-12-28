// Grafite, no quadro. A marca é o preto da ideia central: em bloco no cabeçalho de cada coluna e em barra, à esquerda, nas linhas da
// Lista, como na caixa de resultado do mapa. Nada mais ganha preto. A coluna recua, nos cinzas do mapa, e o cartão fica como a
// fórmula o faz: branco, com o contorno e a sombra da caixa do mapa.
import { avivar, ler, misturar } from './pecas.js';

const barra = (cor) => `linear-gradient(${cor},${cor}) 0 0/4px 100% no-repeat`;

export const receita = ({ S, base }) => {
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá um bloco: aí vale a fórmula.
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  // De coluna a coluna são 294 px, 14 vezes 21: todo vão mostra a mesma fileira de pontos, a 1 px do meio dele. Na altura, o 7
  // põe a primeira fileira no meio do respiro acima das colunas, sem encostar na faixa. O centro em número inteiro dá o ponto do mapa;
  // na metade do pixel, ele sairia mais fraco.
  const pontos = S.bg.pattern === 'dots' ? { padrao: `radial-gradient(circle at 12px 7px,${S.bg.patternColor} 1px,transparent 1px)`, tamanho: '21px 21px' } : {};
  // Os dados saem do texto e do cartão, e não de um cinza escrito à mão: acompanham a cor que a pessoa puser em qualquer dos dois.
  const papel = base.cartao.fundo;
  const cinza = misturar(S.text.color, papel, 0.28);
  return {
    area: pontos,
    coluna: { fundo: '#f4f4f5', borda: '#e4e4e7' },
    // O canto do bloco é o dos cartões, logo embaixo e na mesma largura: o da ideia central (22) faria uma pílula nesta altura.
    cabecalho: emBloco ? { fundo: S.root.bg, texto: S.root.fg, margem: 9, raio: Math.min(Math.max(9, base.cartao.raio), base.cabecalho.raio) } : {},
    nome: { tamanho: base.nome.tamanho + 1 }, // 14 px, como o título do cartão; acompanha a letra e o tamanho que a pessoa puser
    // O círculo do responsável fica atrás do título; dele sai a cor do botão "Adicionar", que mais claro pareceria desligado.
    dados: { etiqueta: misturar(papel, S.text.color, 0.1), etiquetaTexto: cinza, circulo: cinza, circuloTexto: papel },
    // Da altura toda, para acompanhar o canto da linha. Se a ideia central da pessoa some no fundo da linha, a barra leva a cor dela, mais escura ou mais clara, até aparecer.
    lista: emBloco ? { imagem: barra(avivar(S.root.bg, [base.lista.fundo], 3)) } : {},
  };
};
