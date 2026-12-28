// Pastel suave, no quadro. A marca é tom sobre tom: a coluna inteira no tom claro da cor dos seus cartões, como a ideia solta em volta do
// galho no mapa. Sem risco nem bloco no cabeçalho: quem segura o alto da coluna é o nome, maior que os títulos, como a ideia central.
import { claridade, comAlfa, contraste, distancia, matiz, misturar, tom, viveza } from './pecas.js';

export const receita = ({ S, cor, base }) => {
  const pagina = base.area.fundo;
  const cartao = base.cartao.fundo; // a cor do galho, já no ponto em que a letra se lê
  const colorido = viveza(cartao) > 0.04;
  const paginaClara = contraste(pagina, '#18181b') > contraste(pagina, '#ffffff');
  // A paleta forte da pessoa vira pastel antes de tingir a coluna: sem isso, o tom claro dela sairia sujo.
  const suave = colorido ? cartao : tom(cor, Math.max(0, 0.82 - claridade(cor)));
  // Em página clara, a cor sobre quase branco, para não acinzentar; em página escura, um véu da cor já escurecida do cartão.
  const veu = paginaClara ? misturar(misturar(pagina, '#ffffff', 0.85), suave, 0.35) : misturar(pagina, tom(suave, Math.min(0, 0.48 - claridade(suave))), 0.4);
  // O amarelo tão claro vira bege: ele leva mais cor que os outros, até a da manteiga, e quem já a tem fica como está.
  const amarelo = paginaClara && viveza(suave) > 0.04 ? Math.max(0, 1 - Math.abs(matiz(suave) - 90) / 30) : 0;
  const claro = amarelo ? tom(veu, 0.005 * amarelo, 1 + amarelo * Math.max(0, 0.048 / viveza(veu) - 1)) : veu;
  const cheio = colorido || distancia(cartao, suave) < 0.03; // também o cartão cinza, na paleta sem cor da pessoa
  const linha = paginaClara && claridade(cartao) > 0.6 ? claro : cartao; // com a letra clara da pessoa, a linha fica na cor do cartão, e a letra é a dela
  return {
    coluna: { fundo: claro, borda: misturar(claro, paginaClara ? suave : cor, paginaClara ? 0.6 : 0.25) },
    cabecalho: { espessura: 0 },
    nome: { tamanho: Math.min(28, Math.max((base.nome.tamanho * 16) / 13.5, base.titulo.tamanho * 0.9)) }, // 16 px na letra do estilo; com a letra da pessoa, nunca bem menor que os títulos
    cartao: {
      // Com o mouse, o cartão acende: clareia um passo, e a sombra, curta e da cor dele, o levanta. Escurecer tirava a leitura do atraso.
      fundoMouse: cheio ? tom(cartao, 0.02, 0.95) : misturar(cartao, suave, 0.18),
      sombraMouse: `0 4px 10px ${comAlfa(misturar(suave, '#000000', 0.45), 0.28)}`,
    },
    dados: {
      fonte: 'nunito', tamanho: 12.5, cor: misturar(S.text.color, cartao, 0.08),
      // A etiqueta é a mesma cor, mais clara. Com letra clara, quem a faz é a fórmula.
      ...(colorido && claridade(S.text.color) < 0.6 && { etiqueta: misturar(cartao, '#ffffff', 0.6), etiquetaTexto: S.text.color, alerta: misturar(cartao, '#ffffff', 0.6) }),
    },
    // A linha é cheia como o cartão, num tom entre ele e a coluna; o contorno quase some, para não parecer caixa de aviso.
    lista: cheio ? { fundo: misturar(linha, cartao, 0.4), borda: misturar(linha, cartao, 0.7) } : { borda: suave },
  };
};
