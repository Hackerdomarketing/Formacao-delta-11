// Mural de cartolina, no quadro. A marca é a folha da ideia central, presa no alto da coluna com duas fitas e escrita em maiúsculas. O cartão
// é a cartolina de cor cheia do mapa, com a fita que a fórmula já lhe dá e a sombra marrom dura.
import { claridade, comAlfa, contraste, fita, legivel, ler, misturar, sobre, tom, viveza } from './pecas.js';

// Um pedaço de fita inclinado, inteiro numa folha de 32 por 28: tudo cabe entre a folha amarela e a borda da coluna, que corta o que passa dela.
const pedaco = (giro, cor, sombra) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="32" height="28"><g transform="rotate(${giro} 16 14)"><path d="M2 10h28v10H2z" fill="${sombra}" fill-opacity=".16"/><path d="M2 9h28v10H2z" fill="${cor}" fill-opacity=".72"/><path d="M4 9v10M12 9v10M20 9v10M28 9v10" stroke="#fff" stroke-opacity=".4" stroke-width="4"/></g></svg>`,
)}")`;

// A tira amarela no alto da Lista, de cantos redondos: em degradês, o canto não deforma quando a tela alarga. Vai de borda a borda, como as linhas.
const tira = (cor, raio, alto) => {
  const canto = (x, y) => `radial-gradient(circle at ${x ? 0 : raio}px ${y ? 0 : raio}px,${cor} ${raio - 0.5}px,transparent ${raio}px) ${x ? 'right' : 'left'} ${y ? alto - raio : 0}px/${raio}px ${raio}px no-repeat border-box`;
  return [
    canto(0, 0), canto(1, 0), canto(0, 1), canto(1, 1),
    `linear-gradient(${cor} 0 0) center 0/calc(100% - ${2 * raio}px) ${alto}px no-repeat border-box`,
    `linear-gradient(${cor} 0 0) 0 ${raio}px/100% ${alto - 2 * raio}px no-repeat border-box`,
  ].join();
};

export const receita = ({ S, base }) => {
  const { cartao, titulo, coluna } = base;
  const kraft = base.area.fundo;
  // O marrom da sombra é o próprio kraft, bem escuro: em outro fundo, ela segue a cor dele.
  const marrom = tom(kraft, Math.min(0, 0.29 - claridade(kraft)));
  const dura = (x, y) => `${x}px ${y}px 0 ${comAlfa(marrom, 0.32)}`;
  // Num fundo comum, a coluna é o mesmo papel do mural, só um pouco mais escuro; no branco e no escuro, vale a da fórmula.
  const papel = claridade(kraft) > 0.6 && claridade(kraft) < 0.97 ? tom(kraft, -0.03) : coluna.fundo;
  // "+ Adicionar cartão" passa por cima dos furinhos da cortiça, mais escuros que o papel: a leitura é conferida contra eles.
  const secundario = legivel(sobre(S.text.muted, papel), [papel, sobre(S.bg.patternColor, papel)], 4.6);

  // Sem forma, em círculo ou transparente, a ideia central não é uma folha: não há o que prender.
  const folha = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const creme = misturar(S.root.bg, '#ffffff', 0.86); // o papel da tirinha "por Ana Souza", no mapa
  // A fita quase branca some em mural claro, e o canto da folha pareceria cortado: ali ela é bege, de fita crepe, no cabeçalho e no cartão.
  const claro = claridade(kraft) > 0.85;
  const daFita = claro ? misturar(creme, '#a8743c', 0.3) : creme;
  // A fita do cartão sobe 4 px, e não 5: no primeiro da coluna, ela fica solta da sombra do cabeçalho.
  const presa = base.sinal.antes && S.box.fill === 'solid' && (claro ? fita(comAlfa(daFita, 0.72)) : base.sinal);
  const raio = base.cabecalho.raio && Math.min(22, base.cabecalho.raio + 6); // no quadro o canto é mais redondo que os 3 px do mapa

  // A cartolina de cor: o que vale para ela não serve ao cartão branco ou escuro que a pessoa escolher.
  const cartolina = S.box.fill === 'solid' && claridade(titulo.cor) < 0.5 && viveza(cartao.fundo) > 0.05;

  return {
    coluna: { fundo: papel, borda: misturar(papel, S.text.color, 0.14), secundario },
    ...(presa && { sinal: { ...presa, antes: { ...presa.antes, margem: '-4px auto auto calc(50% - 20px)' } } }),
    ...(folha && {
      cabecalho: {
        fundo: S.root.bg, texto: S.root.fg, margem: 9, raio, limite: creme,
        sinal: {
          antes: { margem: '-9px -9.5px auto', altura: '28px', fundo: `${pedaco(-38, daFita, marrom)} left top no-repeat,${pedaco(38, daFita, marrom)} right top no-repeat`, naFrente: true },
          depois: { margem: '0', raio: `${raio}px`, sombra: dura(2, 2) },
        },
      },
    }),
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 15) / 13), caixa: 'uppercase', espaco: '.04em' },
    cartao: {
      contorno: '9px',
      // Com o mouse, o papel se solta do mural: a sombra dura desce, e outra, macia, se abre.
      ...(S.box.shadow === 'paper' && { sombra: dura(2, 3), folga: [2, 3], sombraMouse: `${dura(3, 5)},0 9px 14px ${comAlfa(marrom, 0.26)}` }),
      ...(cartolina && { fundoMouse: tom(cartao.fundo, 0.035, 1.05) }),
    },
    dados: {
      fonte: 'nunito', tamanho: 12.5, cor: misturar(titulo.cor, cartao.fundo, 0.12), circuloTexto: creme, botaoTexto: creme, alerta: creme,
      ...(cartolina && { etiqueta: misturar(cartao.fundo, '#fffaf0', 0.62), etiquetaTexto: titulo.cor }),
    },
    ...(cartolina && {
      lista: {
        fundo: misturar('#fffaf0', cartao.fundo, 0.8), borda: misturar(cartao.fundo, titulo.cor, 0.16),
        // O pé mais escuro é a espessura da cartolina, por cima das listras do papel.
        imagem: `linear-gradient(${comAlfa(marrom, 0.3)} 0 0) 0 100%/100% 2px no-repeat,${fita().imagem}`,
        // Os nomes das colunas usam a cor de texto do mural: se ela não se lê no amarelo, não há tira.
        ...(folha && claridade(kraft) > 0.6 && contraste(base.area.texto, S.root.bg) >= 4.5 && { regua: tira(S.root.bg, 9, 24) }),
      },
    }),
  };
};
