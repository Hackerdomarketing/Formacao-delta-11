// Slide escuro, no quadro. A marca é a placa branca do título do slide: lisa, no alto de cada coluna e, na Lista, atrás dos nomes das
// colunas, na largura das linhas. O resto é a caixa do mapa: cinza, chapada, sem contorno. Cor, só a da faixa e a dos sinais.
import { avivar, claridade, comAlfa, contraste, distancia, legivel, ler, misturar, regua, sobre } from './pecas.js';

export const receita = ({ S, base }) => {
  const { area, coluna, cartao, lista } = base;
  const caixa = cartao.fundo;
  const texto = base.titulo.cor;
  const escuro = claridade(caixa) < 0.6;
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá uma placa: aí vale a fórmula.
  const emPlaca = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const recuado = (fundo) => misturar(S.text.color, fundo, 0.38); // o que se lê de longe sem disputar com o título

  // Com o mouse, o cinza clareia só até onde o prazo e o atraso ainda se leem, e quem avisa é o fio neutro em volta.
  const dados = legivel(misturar(texto, caixa, 0.38), [caixa], 4.7);
  const atraso = escuro ? avivar('#ff6b6b', [caixa], 4.7) : legivel('#b42318', [caixa], 4.7); // como a base o pinta
  const doMapa = legivel(sobre(S.text.muted, caixa), [caixa], 4.7); // se a pessoa muda o secundário, é ele que pinta os dados
  const mouse = [0.04, 0.03, 0.02, 0.01].map((p) => misturar(caixa, texto, p)).find((m) => [dados, doMapa, atraso].every((c) => contraste(c, m) >= 4.6)) ?? caixa;
  const fio = `0 0 0 1px ${misturar(cartao.espessura ? cartao.borda : caixa, texto, 0.45)}`;
  const sombra = cartao.sombra === 'none' ? `0 4px 12px ${comAlfa('#000000', escuro ? 0.5 : 0.16)}` : cartao.sombra; // a que a pessoa puser fica

  // Na Lista, a linha se separa pelo próprio cinza. Se ele some no fundo que a pessoa escolheu, ou se ela pôs contorno na caixa, o contorno fica.
  const semContorno = !cartao.espessura && distancia(lista.fundo, area.fundo) >= 0.025;
  return {
    area: { texto: recuado(area.fundo) },
    coluna: { secundario: recuado(coluna.fundo) },
    // O canto é o dos cartões, logo embaixo e na mesma largura. O número e o "⋯" recuam em cinza, como o "por Ana Souza" da placa do mapa.
    cabecalho: emPlaca ? { fundo: S.root.bg, texto: S.root.fg, secundario: misturar(S.root.fg, S.root.bg, 0.4), margem: 9, raio: Math.min(22, Math.max(9, cartao.raio)) } : {},
    nome: { tamanho: (base.nome.tamanho * 15) / 13 }, // 15 px, acima do título; acompanha a letra e o tamanho que a pessoa puser
    // Numa caixa chapada, é o cinza que se vê de longe: o concluído vai a meio caminho da coluna, e a pronta deixa de chamar como a que falta fazer.
    cartao: { fundoMouse: mouse, sombraMouse: `${fio},${sombra}`, concluido: 0.6 },
    // O círculo é o do mapa, cinza-escuro com a sigla clara: claro, no canto do cartão, ele disputaria com a placa.
    dados: {
      cor: dados, tamanho: 12, etiqueta: misturar(caixa, texto, 0.14), etiquetaTexto: misturar(texto, caixa, 0.26),
      circulo: misturar(caixa, texto, 0.22), circuloTexto: texto, ...(emPlaca && { botao: S.root.bg, botaoTexto: S.root.fg }),
    },
    lista: {
      ...(semContorno && { borda: lista.fundo }),
      // A régua é só reserva: aparece se a pessoa deixar a placa quase da cor do fundo, caso em que a base não a desenha.
      ...(emPlaca && { cabecalho: S.root.bg, cabecalhoTexto: S.root.fg, regua: regua(avivar(sobre(S.root.bg, area.fundo), [area.fundo], 3), 3) }),
    },
  };
};
