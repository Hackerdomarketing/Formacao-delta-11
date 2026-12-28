// Aquarela de domingo, no quadro (da Comunidade, sobre Aquarela). A marca é a folha branca molhada no alto: a tinta da coluna desce em gotas de
// alturas diferentes e some no branco antes do pé. O canto é o da folha cortada, igual nos quatro lados, e sob o nome da coluna não há nada:
// a mancha inteira, o contorno torto e a pincelada são da Aquarela. Na Lista, a mesma água, na linha inteira.
import { claridade, comAlfa, contraste, distancia, legivel, misturar, tom, viveza } from './pecas.js';

// A água é uma camada por gota, que guarda a cor até perto da ponta e acaba numa beira macia. A altura vai no tamanho do fundo, e não dentro do
// degradê, onde o navegador não aceita `min()` com %; o limite em % guarda o branco do pé também no cartão de uma linha. Posição e largura
// (para cada lado) em número são %; em texto, entram como estão.
const PARADAS = [[1, 0], [0.75, 55], [0.55, 78], [0.58, 88], [0, 100]];
const medida = (v) => (typeof v === 'number' ? `${v}%` : v);
const gota = (tinta, x, largura, altura, forca) => `radial-gradient(${medida(largura)} 100% at ${medida(x)} 0,${PARADAS.map(([f, onde]) => `${comAlfa(tinta, forca * f)} ${onde}%`).join()}) 0 0/100% ${altura} no-repeat border-box`;
const banho = (tinta, altura, forca) => `linear-gradient(${comAlfa(tinta, forca)},${comAlfa(tinta, 0)}) 0 0/100% ${altura} no-repeat border-box`;

export const receita = ({ S, cor, base }) => {
  const mesa = base.area.fundo;
  const noite = contraste(mesa, '#ffffff') > contraste(mesa, '#18181b'); // a pessoa pôs um fundo escuro
  const branca = misturar(mesa, '#ffffff', claridade(mesa) > 0.9 ? 0.92 : 0.98);
  // A folha é branca também na página escura, como a letra escura do estilo pede. Só com letra clara em página escura ela vira papel escuro.
  const letraClara = noite && contraste(S.text.color, branca) < 3;
  let folha = branca;
  if (letraClara) { folha = misturar(mesa, S.text.color, 0.08); for (let i = 0; i < 40 && contraste(S.text.color, folha) < 9; i++) folha = tom(folha, -0.02); }
  const letra = legivel(S.text.color, [folha], 4.7);

  // A paleta que a pessoa escolher pode ser forte demais para a letra: a tinta dilui até ela se ler. Sob letra clara, escurece.
  const alvo = Math.min(letraClara ? 7 : 5.5, contraste(letra, folha) * 0.8);
  let tinta = cor;
  const apaga = () => contraste(letra, tinta) < alvo || claridade(tinta) > claridade(letra) === letraClara; // ou fica do outro lado da letra, longe da folha
  for (let i = 0; i < 40 && apaga(); i++) tinta = letraClara ? tom(tinta, -0.02) : misturar(tinta, folha, 0.1);

  // O creme realça o branco da folha. Em página branca a coluna da fórmula é branca, e o pé da folha se perderia nela. Em página de cor
  // viva, vale a da fórmula: noutro tom, a letra que a pessoa der à ideia central deixaria de aparecer no nome.
  const coluna = distancia(base.coluna.fundo, folha) < 0.035 ? misturar(mesa, S.text.color, 0.055) : viveza(mesa) < 0.05 ? tom(base.coluna.fundo, 0.003, 1.3) : base.coluna.fundo;
  // A linha do mapa como o estilo a traz não tem lugar no quadro. A que a pessoa mudar aparece sob o nome, como a fórmula faz.
  const { mode, color, width, dash, tip } = S.line;
  const semRisco = mode === 'mono' && color === 'rgba(70, 60, 50, .55)' && width === 1.4 && !dash && tip === 'none';

  const comum = {
    ...(!noite && { coluna: { fundo: coluna } }),
    ...(semRisco && { cabecalho: { espessura: 0 } }),
    nome: { tamanho: (base.nome.tamanho * 17) / 14 },
    dados: {
      fonte: 'lora', tamanho: 12, // a letra dos dados do mapa
      circulo: letraClara ? misturar(cor, S.text.color, 0.3) : tom(tinta, Math.max(-0.42, 0.3 - claridade(tinta))), circuloTexto: letraClara ? folha : '#ffffff',
      ...((!noite || letraClara) && { botao: S.text.color, botaoTexto: folha }),
    },
  };
  const etiqueta = letraClara ? comAlfa(tom(tinta, 0.3), 0.3) : comAlfa(tom(tinta, -0.2, 1.4), 0.17);
  if (S.box.fill !== 'watercolor') {
    // A pessoa trocou a caixa: o cartão é o dela, sem a água. No que é só papel claro, a tinta da coluna fica na etiqueta e vem com o mouse.
    // No balão sem contorno só a sombra muda: o rabicho não acompanha o fundo do mouse.
    const papel = base.cartao.fundo; const semMouse = S.box.fill === 'balloon' && !base.cartao.espessura;
    return claridade(papel) > 0.94 && viveza(papel) < 0.03 && !letraClara ? { ...comum, cartao: { fundoMouse: semMouse ? papel : misturar(papel, tinta, 0.2) }, dados: { ...comum.dados, etiqueta } } : comum;
  }

  return {
    ...comum,
    cartao: {
      fundo: folha, raio: 12, espessura: 0,
      fundoMouse: misturar(folha, tinta, 0.28), // com o mouse, a tinta chega ao pé
      sombraMouse: `0 4px 12px ${noite ? 'rgba(0,0,0,.4)' : comAlfa(S.text.color, 0.18)}`,
    },
    titulo: { cor: letra },
    dados: { ...comum.dados, etiqueta },
    lista: {
      fundo: folha, borda: misturar(noite ? folha : mesa, letra, 0.14), tinta: misturar(folha, tinta, 0.8), fundoMouse: misturar(folha, tinta, 0.28),
      // Em px: numa linha larga, a gota em % viraria uma faixa reta. No celular ficam três, mais juntas, e a borda ainda ondula.
      imagem: [
        gota(tinta, '90px', '140px', '90%', 0.6), gota(tinta, '320px', '110px', '56%', 0.5), gota(tinta, '560px', '150px', '80%', 0.55),
        gota(tinta, 'calc(100% - 520px)', '130px', '56%', 0.5), gota(tinta, 'calc(100% - 90px)', '140px', '84%', 0.55), banho(tinta, '60%', 0.4),
      ].join(),
    },
    sinal: {
      // Em `depois`, e não em `antes`: é a camada que perde a força sozinha no concluído, em página clara e escura.
      depois: {
        margem: '0', raio: 'var(--q-contorno)', alterna: true,
        fundo: [gota(tinta, 16, 36, 'min(100px,94%)', 0.8), gota(tinta, 56, 24, 'min(50px,66%)', 0.7), gota(tinta, 90, 28, 'min(74px,84%)', 0.75), banho(tinta, 'min(34px,60%)', 0.55)].join(),
      },
      tintas: [tinta],
      previa: { imagem: [gota(tinta, 22, 40, '92%', 1), gota(tinta, 86, 32, '72%', 1), banho(tinta, '45%', 1)].join() },
    },
  };
};
