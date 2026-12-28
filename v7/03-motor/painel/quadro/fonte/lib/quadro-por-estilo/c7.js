// Matrix, no quadro (da Comunidade, sobre Retrô terminal). A única luz da tela é a linha do mapa: fina, contínua e acesa, embaixo do nome de cada
// coluna e dos nomes da Lista. O resto é verde seco sobre preto: sem bloco no cabeçalho, sem halo no cartão e sem moldura na Lista.
import { claridade, comAlfa, contraste, legivel, ler, misturar, tom, viveza } from './pecas.js';

export const receita = ({ S, base }) => {
  const { fundo } = base.cartao;
  const chao = base.area.fundo;
  const verde = base.titulo.cor; // o texto do mapa, já legível no cartão
  const contorno = base.cartao.espessura ? base.cartao.borda : verde;
  // A linha do mapa, na cor que a pessoa der a ela. Se cada galho tem a sua, ela fica neutra: a do texto, um passo atrás.
  const fio = legivel(S.line.mode === 'branch' ? misturar(S.text.color, chao, 0.2) : base.cabecalho.linha, [chao, base.coluna.fundo], 3);
  const acesa = S.line.glow; // sem o brilho da linha no mapa, a linha fica e a luz sai
  const ideiaCheia = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;

  // O bloco só existe se a pessoa pinta a ideia central de uma cor que não é a do texto nem a da linha. Aí a luz sai de trás do nome e fica embaixo dele.
  const emBloco = !!base.cabecalho.fundo && ![S.text.color, S.line.color].includes(S.root.bg);

  // Com o mouse, o fundo anda para o verde até onde os dados ainda se leem. Na caixa colorida pela pessoa, vai para longe do texto.
  const dados = misturar(verde, fundo, 0.3);
  const passo = [0.1, 0.08, 0.06].find((p) => contraste(dados, misturar(fundo, verde, p)) >= 4.5);
  const colorida = viveza(fundo) >= 0.05;
  const aceso = passo && !colorida ? misturar(fundo, verde, passo) : misturar(fundo, claridade(verde) > claridade(fundo) ? '#000000' : '#ffffff', 0.15);

  // A luz em volta da linha, na força do mapa: forte rente ao traço, some a 10 px e dá a volta nas duas pontas, sem corte reto.
  // O `calc` da largura é para a prévia do painel: com `8px` puro, ela toma a luz por um desenho de tamanho fixo e a tira do lugar.
  // `alto` é até onde ela vai de cada lado; `onde`, a beira do traço (bottom, top) ou o meio dele (center); `recuo`, onde ela começa, 8 px antes da ponta do traço.
  const luz = (onde, alto, recuo) => {
    const cai = `${comAlfa(fio, 0.38)},${comAlfa(fio, 0.25)} 30%,${comAlfa(fio, 0.08)} 65%,${comAlfa(fio, 0)}`;
    const altura = onde === 'center' ? alto * 2 : alto;
    const ponta = (lado, dentro) => `radial-gradient(8px ${alto}px at ${dentro} ${onde},${cai}) ${lado} ${recuo}px ${onde === 'top' ? 'top' : 'bottom'}/calc(8px) ${altura}px no-repeat`;
    const meio = onde === 'center' ? [`linear-gradient(to top,${cai}) center bottom ${alto}px`, `linear-gradient(${cai}) center bottom`] : [`linear-gradient(to ${onde === 'top' ? 'bottom' : 'top'},${cai}) center ${onde}`];
    return [...meio.map((m) => `${m}/calc(100% - ${2 * recuo + 16}px) ${alto}px no-repeat`), ponta('left', 'right'), ponta('right', 'left')].join();
  };
  // A prévia do painel mostra o pé do cabeçalho a 40%, e ali o traço de 1 px quase some. Esta camada o repõe com 1 px cheio só nela, onde a
  // caixa tem 20 px de altura; no quadro, com 40 ou mais, a conta dá zero. A linha que a pessoa tracejou fica sem ela, que taparia os vãos.
  const naPrevia = S.line.dash ? '' : `linear-gradient(${fio} 0 0) center bottom/calc(100% - 15px) clamp(0px,calc((40px - 100%) / 8),2.5px) no-repeat,`;
  // Na Lista, o traço sobe 5 px: o bloco dos nomes corta em 30 px, e a luz precisa dos dois lados.
  const traco = base.cabecalho.espessura;
  const reguaAcesa = [`linear-gradient(${fio} 0 0) center bottom 5px/calc(100% - 28px) ${traco}px no-repeat`, ...(acesa ? [luz('center', 5 + traco / 2, 6)] : [])].join();

  // A linha da Lista é uma tira sem moldura, um passo mais clara que o cartão. Caixa colorida pela pessoa fica na cor dela, e caixa clara, com o
  // contorno da fórmula: branco sobre papel, a tira sumiria.
  const tira = colorida ? fundo : misturar(fundo, verde, 0.09);
  const emTiras = claridade(fundo) < 0.6;
  const passoTira = [0.13, 0.1].find((p) => contraste(dados, misturar(tira, verde, p)) >= 4.5) ?? 0.07;

  // O tracejado é o da caixa do mapa, mais fraco que o título e que a linha acesa. O contorno que a pessoa pinta de outra cor fica inteiro.
  // Com o mouse, ele se fecha num traço contínuo de 2 px, sem luz: o anel de fora tem o tom que a fórmula dá ao contorno com o mouse.
  const recuada = base.cartao.espessura && [S.text.color, S.line.color].includes(S.box.borderColor) ? misturar(contorno, fundo, 0.35) : null;
  const parado = recuada || contorno;
  const anel = viveza(parado) >= 0.05 ? tom(parado, contraste(fundo, '#ffffff') > contraste(fundo, '#18181b') ? 0.05 : -0.07, 1.1) : contorno;

  return {
    area: { texto: misturar(S.text.color, chao, 0.3) },
    coluna: { borda: misturar(base.coluna.fundo, fio, 0.3), secundario: misturar(S.text.color, base.coluna.fundo, 0.3) },
    cabecalho: {
      ...(!emBloco && { fundo: comAlfa(S.root.bg, 0), texto: base.coluna.texto }), linha: fio,
      ...(acesa && { sinal: { ...(!emBloco && { imagem: naPrevia + luz('bottom', 10, 1) }), antes: { margem: 'auto 1px -7px 1px', altura: '7px', fundo: luz('top', 7, 0) } } }),
    },
    nome: { tamanho: base.nome.tamanho * 1.2 }, // 15 px, a medida da ideia central; acompanha o ajuste da pessoa
    cartao: {
      ...(S.box.shadow === 'none' && { sombra: 'none' }),
      ...(recuada && { borda: recuada }),
      fundoMouse: aceso, tracoMouse: 'solid', sombraMouse: `0 0 0 1px ${anel}`,
    },
    titulo: { peso: S.text.weight },
    // O círculo é escuro com a sigla verde, como no mapa: não disputa com o título, nem com o riscado do concluído.
    dados: {
      fonte: 'jet', cor: dados, etiquetaTexto: misturar(verde, fundo, 0.26),
      circulo: misturar(fundo, verde, 0.21), circuloTexto: misturar(verde, fundo, 0.26), ...(ideiaCheia && { botao: S.root.bg, botaoTexto: S.root.fg }),
    },
    lista: { ...(emTiras && { fundo: tira, borda: tira, fundoMouse: colorida ? aceso : misturar(tira, verde, passoTira) }), regua: reguaAcesa },
    ...(S.box.shadow === 'none' && { sinal: { ...base.sinal, previa: { ...base.sinal.previa, sombra: 'none' } } }), // sem halo também nos cartõezinhos do painel
  };
};
