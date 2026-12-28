// Brutalista, no quadro. A marca é a sombra dura em dois andares: preta no cartão e da cor da faixa na coluna, com o traço grosso do mapa
// em tudo e maiúsculas largas. Quem troca a sombra ou tira o contorno da caixa vê a troca também na coluna.
import { contraste, ler } from './pecas.js';

export const receita = ({ S, faixa, base }) => {
  const { fill, border, borderColor, shadow } = S.box;
  const doGalho = borderColor === 'branch';
  // A cor como está em S, sem passar pela base: sem contorno, a base a troca por cinza, e a sombra do mapa continua com ela.
  const traco = !doGalho && ler(borderColor)?.[3] ? borderColor : base.cartao.borda;
  // Ao lado da faixa, o galho diria outra cor: a coluna fica com a do texto. E o traço que some no fundo dá lugar ao da base.
  const daColuna = doGalho ? S.text.color : traco;
  const emCaixa = ['solid', 'outline', 'balloon'].includes(fill); // com outra caixa, o cartão e a Lista são os dela
  const contornada = emCaixa && border > 0 && contraste(daColuna, base.area.fundo) >= 1.5;
  const dura = shadow === 'hard';
  // A faixa cobre o contorno de cima. Uma linha da mesma grossura logo abaixo dela fecha a caixa, por cima da textura que a pessoa puser no fundo.
  const FAIXA = 4; // a altura da faixa, em quadro.css
  const tampa = `linear-gradient(${contornada ? daColuna : base.coluna.borda} ${FAIXA + base.cartao.espessura}px, transparent 0)`;
  const { padrao, tamanho } = base.coluna;
  // A etiqueta é o bloco da ideia central, como o "Passo 1" do mapa. Bloco que não se vê no cartão não serve.
  const bloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] === 1 && contraste(S.root.bg, base.cartao.fundo) >= 3;

  return {
    coluna: {
      ...(border > 0 && { espessura: base.cartao.espessura }),
      ...(contornada && { borda: daColuna }),
      ...(emCaixa && border > 0 && { padrao: padrao === 'none' ? tampa : `${tampa},${padrao}`, tamanho: padrao === 'none' ? 'auto' : `auto,${tamanho}` }),
      ...(dura && { sombra: `6px 6px 0 ${faixa || daColuna}` }), // os 6 px da caixa em destaque do mapa
    },
    cabecalho: { espessura: Math.min(4, Math.max(1, S.line.width)) },
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 16) / 13) }, // 16 px: quem dá nome ao grupo fala mais alto que o título, de 14
    titulo: S.text.caps ? { caixa: 'uppercase', espaco: '.03em' } : {},
    dados: { fonte: 'grotesk', ...(bloco && { etiqueta: S.root.bg, etiquetaTexto: S.root.fg }) },
    ...(dura && emCaixa && {
      cartao: { sombra: `4px 4px 0 ${traco}`, folga: [4, 4], sombraMouse: `6px 6px 0 ${traco}` }, // com o mouse, o bloco sobe até a medida da coluna
      lista: { imagem: `linear-gradient(${traco} 0 0) 0 100%/100% 3px no-repeat, linear-gradient(${traco} 0 0) 100% 0/3px 100% no-repeat` }, // a sombra dura em L, por dentro da linha
    }),
  };
};
