// Aquarela, no quadro. A marca é a mancha de tinta inteira: o cartão é a própria tinta, clara no meio e carregada na beira, sobre uma folha
// mais clara que a mesa. Sob o nome da coluna, a pincelada que o mapa põe sob a ideia central, na cor dos cartões dela. Na Lista, a
// mesma tinta atrás do título, que se dissolve no papel antes da coluna seguinte.
import { claridade, comAlfa, contraste, misturar, tom } from './pecas.js';

// Na tabela, a tinta acaba com a coluna do título, em qualquer janela. No celular (janela até 900 px, linha até 866 por dentro) ela passa tanto do fim da
// linha que a parte que se dissolve fica de fora: ali os dados vêm embaixo do título, sobre a tinta.
const ATE_O_TITULO = 'max(43.5% - 88px,min(165%,(867px - 100%)*9999))';
const pincelada = (claro, forte) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none"><defs><radialGradient id="g" cx=".38" cy=".42" r=".7"><stop offset="0" stop-color="${claro}"/><stop offset="1" stop-color="${forte}"/></radialGradient><linearGradient id="f"><stop offset=".62" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient><mask id="m"><path d="M-2 -5H100V105H-2Z" fill="url(#f)"/></mask></defs><path d="M-2 -5H100V105H-2Z" fill="url(#g)" mask="url(#m)"/></svg>`,
)}") 0 0/${ATE_O_TITULO} 100% no-repeat`;

export const receita = ({ S, cor, base }) => {
  const mesa = base.area.fundo;
  const noite = contraste(mesa, '#ffffff') > contraste(mesa, '#18181b'); // a pessoa pôs um fundo escuro
  const aguada = S.box.fill === 'watercolor'; // se ela troca a caixa, o cartão e a coluna são os da fórmula; ficam a pincelada e o nome
  const folha = noite || !aguada ? base.coluna.fundo : misturar(mesa, '#ffffff', 0.7);
  // Em fundo escuro com a letra escura do estilo, a mancha continua clara, como no mapa: a água clareia para o branco, e não para a folha.
  const manchaClara = noite && contraste(S.text.color, folha) < 4.7;
  const papel = manchaClara ? '#ffffff' : folha;
  const letraClara = noite && !manchaClara;
  // A paleta que a pessoa escolher pode ser forte demais para a letra: a tinta dilui até ela se ler. Sob letra clara, escurece.
  let tinta = cor;
  const letra = noite ? S.text.color : base.titulo.cor;
  for (let i = 0; i < 40 && contraste(letra, tinta) < (letraClara ? 7 : 5.5); i++) tinta = letraClara ? tom(tinta, -0.02) : misturar(tinta, papel, 0.1);
  const [claro, medio] = [misturar(tinta, papel, 0.62), misturar(tinta, papel, 0.25)];
  const mancha = `radial-gradient(ellipse 85% 110% at 38% 42%,${claro} 0%,${medio} 62%,${tinta} 100%)`;
  // A beira, onde a tinta junta ao secar: o pigmento escorre para baixo e para a direita, e em cima e à esquerda quase não há fio. Na tinta
  // escura, a beira acende.
  const lado = letraClara ? 1 : -1;
  const beira = (fio, forca, esfumado, dentro) => [
    `inset -${fio}px -${fio}px ${fio * 1.5}px ${comAlfa(tom(tinta, 0.13 * lado, 1.25), forca)}`,
    `inset 0 0 ${fio * 2}px ${comAlfa(tom(tinta, 0.1 * lado, 1.25), forca * 0.8)}`,
    `inset -2px -3px ${esfumado}px ${comAlfa(tom(tinta, 0.08 * lado, 1.3), dentro)}`,
  ].join();
  const linha = manchaClara ? misturar(tinta, papel, 0.72) : folha; // na Lista, título e dados se leem na mesma linha
  const naLista = misturar(tinta, linha, 0.35); // o mais forte que a tinta chega na Lista
  const nome = noite && contraste(S.root.fg, folha) < 3 ? misturar(folha, '#ffffff', 0.85) : null; // o nome escuro do mapa some no fundo escuro

  return {
    coluna: { texto: nome, ...(aguada && { fundo: folha, ...(!noite && { borda: misturar(mesa, S.text.color, 0.1) }) }) },
    // A pincelada toma o lugar da divisória: reta embaixo e dissolvida nas pontas, como a do mapa.
    cabecalho: { texto: nome, espessura: 0, sinal: { depois: { margem: 'auto 9px 3px 9px', altura: '9px', fundo: `radial-gradient(ellipse 50% 100% at 50% 100%,${tinta} 0%,${misturar(tinta, folha, 0.35)} 60%,transparent 100%)` } } },
    nome: { tamanho: (base.nome.tamanho * 17) / 14 },
    dados: {
      fonte: 'lora', tamanho: 12, // a letra dos dados do mapa
      // O círculo é a mesma tinta, sem água; a etiqueta, onde a água a levantou.
      ...(!letraClara && { circulo: tom(tinta, Math.max(-0.42, 0.3 - claridade(tinta))), circuloTexto: '#ffffff' }),
      ...(!letraClara && aguada && { etiqueta: comAlfa(misturar(tinta, '#ffffff', 0.9), 0.6) }),
      ...(!noite && { botao: S.text.color }),
    },
    ...(aguada && {
      cartao: {
        fundo: medio, espessura: 0, folga: [0, 0], sombra: beira(1, 0.55, 9, 0.5),
        sombraMouse: `${beira(1.5, 0.75, 12, 0.7)},0 4px 12px ${noite ? 'rgba(0,0,0,.4)' : comAlfa(S.text.color, 0.18)}`,
        contorno: ['22px 16px 20px 13px/20px 22px 14px 18px', '14px 22px 15px 21px/20px 14px 21px 13px', '18px 13px 22px 16px/22px 17px 13px 21px'],
      },
      ...(manchaClara && { titulo: { cor: S.text.color } }),
      lista: { fundo: linha, borda: naLista, imagem: pincelada(misturar(tinta, linha, 0.72), naLista), tinta: naLista },
      sinal: { imagem: mancha, tintas: [tinta, claro], previa: { imagem: mancha } },
    }),
  };
};
