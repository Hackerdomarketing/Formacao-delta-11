// Recreio, no quadro (da Comunidade, sobre Mural de cartolina). A marca é o balanço: do galho grosso do mapa saem uma barra, embaixo do nome da
// coluna, e duas cordas que descem dela e seguram cada cartão no de cima. A coluna é creme, sobre o papel pardo.
import { avivar, claridade, comAlfa, contraste, misturar, sobre, tom, viveza } from './pecas.js';

export const receita = ({ S, cor, base }) => {
  const { cartao, titulo } = base;
  // O papel da tirinha "por Ana Souza", no mapa, com um toque da cor de fundo: a coluna acompanha o fundo que a pessoa escolher.
  const mural = base.area.fundo;
  const creme = misturar(misturar(sobre(S.root.bg, mural), '#ffffff', 0.86), mural, 0.03);
  // Na linha de uma cor só, a corda é a cor que a pessoa escolheu. Ela só escurece se sumisse no creme.
  // Na cor do galho, a viveza tem teto: no mapa ele é canetão gasto, e o verde e o laranja cheios pesariam mais que o cartão.
  const corda = avivar(S.line.mode === 'branch' ? tom(cor, -0.18, Math.min(1, 0.12 / viveza(cor))) : sobre(base.cabecalho.linha, creme), [creme], 3.1);
  // A grossura do galho no mapa. Com seta ou bolinha, até 3 px: mais grossa, a barra as esconderia.
  const px = Math.min(S.line.tip === 'none' ? 5 : 3, Math.max(2, Math.round(S.line.width)));
  const solida = S.box.fill === 'solid';
  const cheio = solida && claridade(titulo.cor) < 0.5 && viveza(cartao.fundo) > 0.05;

  // O vão entre dois cartões é de 8 px mais a folga, e a corda o atravessa inteiro. No primeiro, são 8 px até a barra, e o resto fica por trás dela.
  const tabua = S.box.shadow === 'paper';
  const folga = Math.max(tabua ? px : cartao.folga[1], base.sinal.folga?.[1] || 0);
  const alto = 8 + Math.min(px, folga);
  const b = cartao.espessura; // as camadas do cartão se medem por dentro do contorno dele
  const traco = S.line.dash ? `linear-gradient(0deg,${corda} 3px,transparent 3px 6px,${corda} 6px)` : `linear-gradient(${corda} 0 0)`;
  // A largura vem escrita para a base manter as cordas inteiras no concluído e no foco, por baixo do anel.
  // Mais finas que a barra, descem na linha do título e na do círculo, a 12 px da beira. Em canto mais redondo, vão para onde a curva acaba.
  const beira = ['doodle', 'watercolor'].includes(S.box.fill) ? 20 : Math.min(20, Math.max(12, S.box.radius));
  const fio = Math.min(px, 4);
  const cordas = { margem: `${-(alto + b)}px ${beira - b}px calc(100% + ${b}px)`, largura: `calc(100% - ${2 * (beira - b)}px)`, fundo: `${traco} 0 0/${fio}px 100% no-repeat,${traco} 100% 0/${fio}px 100% no-repeat` };
  // Na Lista, o pé da linha é a mesma tábua. Nas outras caixas, mais leves, ele é mais fino.
  const pe = `${S.line.dash ? `repeating-linear-gradient(90deg,${corda} 0 12px,transparent 12px 18px)` : `linear-gradient(${corda} 0 0)`} 0 100%/100% ${solida ? Math.max(2, px - 1) : Math.max(1, px - 2)}px no-repeat border-box`;
  // O cabeçalho da Lista é papel pardo claro, entre o fundo e o creme: em creme, ele parecia mais um cartão. Em fundo escuro fica perto
  // do fundo, com a letra creme: no meio do caminho viraria um cinza de botão desligado.
  const pardo = misturar(mural, creme, claridade(mural) < 0.5 ? 0.16 : 0.45);
  const { antes, imagem, ...resto } = base.sinal; // sem a fita e as listras do Mural

  return {
    coluna: { fundo: creme, padrao: 'none', borda: misturar(creme, S.text.color, 0.16) },
    cabecalho: { fundo: 'transparent', texto: S.root.fg, linha: corda, espessura: px, ponta: S.line.tip },
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 15) / 13) },
    cartao: {
      contorno: '10px', folga: [tabua ? 0 : cartao.folga[0], folga],
      // A espessura da tábua. Ela e as cordas ficam inteiras no concluído: quem clareia é o cartão, e o balanço não muda de cor no meio.
      ...(tabua && { sombra: `0 3px 0 ${corda}`, sombraMouse: `0 5px 0 ${corda},0 10px 14px ${comAlfa(corda, 0.3)}` }),
      ...(cheio && { fundoMouse: tom(cartao.fundo, 0.035, 1.05) }),
    },
    dados: {
      fonte: 'nunito', tamanho: 12.5, cor: misturar(titulo.cor, cartao.fundo, 0.12),
      ...(cheio && { circuloTexto: creme, botaoTexto: creme, alerta: creme, etiqueta: misturar(cartao.fundo, '#fffaf0', 0.62), etiquetaTexto: titulo.cor }),
    },
    // Em outra caixa, o desenho dela fica (o sublinhado, a mancha, o traço de caneta), e as cordas também. No balão, quem liga é o rabicho.
    sinal: { ...resto, ...(!solida && { imagem }), antes: S.box.fill === 'balloon' ? antes : cordas, previa: solida ? { sombra: `0 1px 0 ${corda}` } : resto.previa || {} },
    lista: {
      cabecalho: pardo, cabecalhoTexto: [S.root.fg, S.text.color].find((c) => contraste(c, pardo) >= 4.5) || creme, cabecalhoRaio: Math.min(16, base.cabecalho.raio + 7),
      // A cor de cartão que a pessoa escolhe aparece também na linha.
      ...(S.box.bgColor === 'branch' && { fundo: creme, borda: creme, fundoMouse: misturar(creme, cartao.fundo, 0.3) }),
      imagem: [pe, !solida && (base.sinal.lista || imagem)].filter(Boolean).join(),
    },
  };
};
