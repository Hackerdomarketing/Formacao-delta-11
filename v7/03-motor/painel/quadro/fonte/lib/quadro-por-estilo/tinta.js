// Livro, no quadro. A marca é a cabeça de página: o nome da coluna em maiúsculas pequenas sobre régua dupla, como a ideia de destaque do mapa.
// O resto é um papel só, texto leve e uma letra só, e a Lista é um sumário de linhas pontilhadas.
import { legivel, misturar, sublinhado } from './pecas.js';

// Em letra de mão ou de cartaz, só maiúsculas não se leem.
const SEM_MAIUSCULAS = ['caveat', 'quill', 'kalam', 'patrick', 'marker', 'amatic', 'bangers'];

export const receita = ({ S, cor, base }) => {
  const papel = base.area.fundo;
  const semCaixa = S.box.fill === 'underline';
  const folha = semCaixa ? papel : base.cartao.fundo; // o fundo do cartão
  const tinta = legivel(base.titulo.cor, [folha], 4.5);
  const regua = legivel(base.cabecalho.linha, [base.coluna.fundo, papel], 3); // a cor da linha do mapa, levada a aparecer no fundo que a pessoa puser
  const e = base.cabecalho.espessura;
  // Se a pessoa deu fundo ou forma à ideia central, ela deixa de ser cabeça de página; se trocou a caixa, o cartão é o dela. Aí vale a fórmula.
  const cabeca = S.root.shape === 'none';
  // A linha sob o título é a que o mapa põe sob a ideia: na cor do texto ou, com uma cor por galho, na do galho.
  const porGalho = S.line.mode === 'branch';
  const linha = legivel(porGalho ? cor : tinta, [papel], 3);
  const pontos = legivel(misturar(papel, regua, 0.6), [papel], 3);
  // a textura do papel também dentro da linha da Lista: a linha lisa a deixava em tiras, só nos vãos e nas margens
  const grao = S.bg.pattern === 'paper' ? `,radial-gradient(${S.bg.patternColor} .6px,transparent .8px) 0 0/7px 7px,radial-gradient(${S.bg.patternColor} .5px,transparent .7px) 0 0/11px 11px` : '';
  return {
    coluna: { padrao: 'none' }, // a textura fica no fundo da tela: nos vãos de 8 px ela parecia sujeira
    ...(cabeca && {
      // a segunda régua, 2 px acima da divisória e da mesma grossura; no traço tracejado, uma só
      cabecalho: { linha: regua, ...(!S.line.dash && { sinal: { imagem: `linear-gradient(${regua} 0 0) center bottom ${e + 2}px/calc(100% - 2*var(--q-margem)) ${e}px no-repeat` } }) },
      ...(!SEM_MAIUSCULAS.includes(base.nome.fonte) && { nome: { tamanho: Math.max(12, base.nome.tamanho * 0.9), caixa: 'uppercase', espaco: '.08em' } }), // 12,5 px
    }),
    titulo: { tamanho: base.titulo.tamanho + 0.5, peso: S.text.weight, altura: 22 / 15 }, // 15 px em linhas de 22: no pixel inteiro
    dados: {
      fonte: S.text.font === 'lora' ? 'lora' : 'serif', tamanho: 12, // a letra de livro, como na pílula do mapa; menor que 12 ela some
      etiquetaTexto: misturar(folha, tinta, 0.82), // a menor letra do cartão: mais escura que o prazo, mais clara que o título
      circulo: legivel(misturar(folha, tinta, 0.75), [folha], 5.2), circuloTexto: folha, // na tinta cheia, era a mancha mais escura do cartão; os 5,2 guardam a letra clara em texto de cor
    },
    ...(semCaixa && {
      // Contorno leve, para a linha do título ser o traço mais forte; em fundo preto a mistura sumia, e aí ele clareia. A borda que a pessoa põe na
      // caixa engrossa essa linha, como no mapa. O 1,25, que a tela mostra como 1, diz à base que o contorno fica: com 1 fixo, ela o tirava.
      cartao: { fundo: papel, borda: legivel(misturar(papel, tinta, 0.16), [papel], 1.3), espessura: S.box.border ? 1.25 : 1, sombra: 'none' },
      // Pontos de 1 px do começo ao fim do texto (o recuo da linha é 14 de cada lado), 4 px acima do pé, para não encostar no contorno do mouse.
      lista: { fundo: papel, borda: papel, imagem: `repeating-linear-gradient(90deg,${pontos} 0 1px,transparent 1px 4px) center bottom 4px/calc(100% - 28px) 1px no-repeat${grao}` },
      // Na prévia não há régua no cabeçalho: é a linha do cartãozinho, no pé e solta do título, que mostra a cor da linha do mapa.
      sinal: { ...sublinhado(linha, Math.max(1, Math.min(3, S.box.border))), previa: { imagem: `linear-gradient(${porGalho ? linha : regua} 0 0) center bottom/calc(100% - 6px) 1px no-repeat` } },
    }),
  };
};
