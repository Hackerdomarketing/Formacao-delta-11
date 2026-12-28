// Rabisco, no quadro. A marca é a caneta que vai e volta: o rabisco vermelho-alaranjado da ideia central embaixo do nome da coluna, e o
// contorno de duas voltas do mapa, na cor do galho, no cartão e na Lista. O resto é papel liso.
import { claridade, comAlfa, contraste, legivel, matiz, misturar, viveza } from './pecas.js';

// Traços de caneta numa folha de `l` por `a`, que estica com o lugar sem engrossar a linha. `partes`: [caminho, grossura, opacidade].
// `nota` são as escolhas da pessoa que não mudam o desenho, mas também não podem tirá-lo: a base refaz o que está igual ao de fábrica.
const caneta = (partes, cor, nota, onde, [l, a] = [100, 100], [vx, vy] = [1, 1]) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${l} ${a}" preserveAspectRatio="none"><desc>${nota}</desc><g fill="none" stroke="${cor}" stroke-linecap="round" stroke-linejoin="round" transform="matrix(${vx} 0 0 ${vy} ${vx < 0 ? l : 0} ${vy < 0 ? a : 0})">${partes.map(([d, px, op = 1]) => `<path d="${d}" stroke-width="${px}" stroke-opacity="${op}" vector-effect="non-scaling-stroke"/>`).join('')}</g></svg>`,
)}") ${onde} no-repeat`;

// Ida e volta sem levantar a caneta. Três, para que colunas vizinhas não tenham o mesmo rabisco.
const VAIVEM = [
  'M1 34C22 4 60 30 98.8 8C74 52 38 36 6 68C30 48 56 88 80 78',
  'M1 12C30 36 64 0 98.8 24C70 40 44 60 12 58C38 76 66 56 91 88',
  'M1 30C28 2 56 24 98.8 14C76 56 42 40 8 72C30 54 48 86 69 80',
];

// Uma volta da caneta em cada lado: a que distância da beira ela começa e acaba, em px (de cima para baixo, da esquerda para a direita), e
// quanto balança no caminho. O quinto número é a ponta: a volta chega ali pelo canto, passa do começo e sobra solta.
const NO_CARTAO = [
  { alto: [2.2, 2, -1, 1], baixo: [1.8, 2, 1.2, -0.8], esquerda: [3.2, 3.2, -0.6, 0.4], direita: [3.2, 3.2, 0.5, -0.8] },
  { alto: [0.9, 2.8, -0.3, -1.8, 3.8], baixo: [3.4, 2.6, -2.6, -1.2], esquerda: [5.6, 5, 0.2, -0.6], direita: [5.8, 5, -0.4, -0.6] },
];
// Na linha da Lista, a segunda volta sai de dentro, cruza a primeira no meio do alto e acaba por fora; embaixo, o contrário.
const NA_LISTA = [
  { alto: [1.6, 1.6, -0.4, 0.4], baixo: [1.6, 1.6, 0.4, -0.4], esquerda: [1.4, 1.4], direita: [1.4, 1.4] },
  { alto: [4.4, 1, -0.8, -0.2], baixo: [1, 4, -0.2, -1], esquerda: [3.6, 3.6], direita: [3.4, 3.4] },
];

// As duas voltas em oito partes: os cantos, de `l` por `a` px, têm o mesmo tamanho em qualquer altura, e só os lados esticam entre eles.
const contorno = (voltas, [l, a], cor, nota, px, [fina, clara]) => {
  const canto = (x, y) => `M${x} ${a}C${x} ${a * 0.36} ${x + (l - x) / 3} ${y} ${l} ${y}`;
  const deitado = ([de, ate, m, n, ponta]) => `M${ponta ? 1 : 0} ${de}C34 ${de + m} 66 ${ate + n} 100 ${ate}${ponta ? `M0 ${ponta}L8 ${ponta + 0.8}` : ''}`;
  const dePe = ([de, ate, m = 0, n = 0]) => `M${de} 0C${de + m} 34 ${ate + n} 66 ${ate} 100`;
  const [largo, comprido] = [`calc(100% - ${2 * l}px)`, `calc(100% - ${2 * a}px)`];
  return [
    [(v) => canto(v.esquerda[0], v.alto[4] ?? v.alto[0]), `0 0/${l}px ${a}px`, [l, a], [1, 1]],
    [(v) => canto(v.direita[0], v.alto[1]), `100% 0/${l}px ${a}px`, [l, a], [-1, 1]],
    [(v) => canto(v.direita[1], v.baixo[1]), `100% 100%/${l}px ${a}px`, [l, a], [-1, -1]],
    [(v) => canto(v.esquerda[1], v.baixo[0]), `0 100%/${l}px ${a}px`, [l, a], [1, -1]],
    [(v) => deitado(v.alto), `${l}px 0/${largo} ${a}px`, [100, a], [1, 1]],
    [(v) => deitado(v.baixo), `${l}px 100%/${largo} ${a}px`, [100, a], [1, -1]],
    [(v) => dePe(v.esquerda), `0 ${a}px/${l}px ${comprido}`, [l, 100], [1, 1]],
    [(v) => dePe(v.direita), `100% ${a}px/${l}px ${comprido}`, [l, 100], [-1, 1]],
  ].map(([parte, onde, folha, virada]) => caneta([[parte(voltas[0]), px], [parte(voltas[1]), px * fina, clara]], cor, nota, onde, folha, virada)).join(',');
};

const azul = (c) => !!c && viveza(c) > 0.04 && matiz(c) > 210 && matiz(c) < 290;

export const receita = ({ S, base, cor, n }) => {
  // Dos dois azuis da paleta, o vivo vai para a faixa azul e o marinho para a cinza: a fórmula os dá ao contrário. Só enquanto os dois são azuis.
  const [ceu, marinho] = [S.palette[0], S.palette[6]];
  const doisAzuis = azul(ceu) && azul(marinho) && claridade(ceu) > claridade(marinho);
  const trocado = doisAzuis && cor === marinho ? ceu : doisAzuis && cor === ceu ? marinho : cor;
  // O marinho cheio pesaria mais que as outras colunas e se confundiria com o anel do foco: no cartão claro, a cor escura do galho clareia.
  const papel = base.cartao.fundo;
  const daColuna = claridade(trocado) < claridade(papel) && contraste(trocado, papel) > 5 ? misturar(trocado, papel, 0.25) : trocado;
  const tinta = S.box.borderColor === 'branch' ? daColuna : base.cartao.borda; // a cor de contorno que a pessoa escolheu
  const nota = `${S.family} ${S.palette} ${S.line.color} ${S.root.bg}`;
  // O mesmo para a borda da Lista, que não tem onde levar a nota: a cor do cartão com um fio de transparência que não se vê. Sem ela, trocar a
  // paleta ou a cor do contorno poria uma terceira linha em volta das duas voltas.
  const escolhas = [...S.palette, S.box.borderColor].reduce((t, c) => t + claridade(c) + viveza(c), 0);
  const semBorda = comAlfa(papel, 1 - escolhas / 1000);
  const px = S.box.border;
  const comVoltas = S.box.fill === 'doodle' && px > 0; // com outra caixa, o cartão e a Lista são os dela
  // 18 por 14 px no canto de fábrica; o que a pessoa escolhe abre ou fecha, até onde cabe no cartão de uma linha.
  const canto = [18, 14].map((v) => Math.round(Math.min(20, Math.max(9, (v * S.box.radius) / 14))));
  const sobra = Math.max(0, px / 2 - 1); // a caixa mais grossa cresce para fora, sem chegar no texto
  return {
    // O rabisco é o oval da ideia central; com outra forma, o mapa não tem o vermelho, e o cabeçalho é o da fórmula.
    ...(S.root.shape === 'circle' && {
      cabecalho: {
        espessura: -S.line.width, // fica 0: o rabisco toma o lugar da régua, também quando a pessoa engrossa a linha
        sinal: { imagem: caneta([[VAIVEM[n % 3], Math.min(2.4, Math.max(1.2, S.line.width / 1.3))]], legivel(S.ui.sel, [base.coluna.fundo], 3), nota, 'var(--q-margem) calc(100% - 1px)/66% 10px') },
      },
    }),
    nome: { tamanho: Math.max(base.nome.tamanho, Math.min(22, (base.nome.tamanho * 17) / 14)) }, // 17 px: maior que o título, como a ideia central
    dados: { fonte: 'patrick', tamanho: 13 },
    ...(comVoltas && {
      cartao: { espessura: -px, contorno: canto.map((v) => `${v}px`).join('/'), fundoMouse: misturar(papel, tinta, 0.05) }, // fica 0: o contorno é o desenho, na grossura da caixa
      sinal: {
        depois: { margem: `${-1 - sobra}px ${-3 - sobra}px`, alterna: true, fundo: contorno(NO_CARTAO, canto, tinta, nota, px, [0.6, 0.6]) },
        previa: { sombra: `0 0 0 1px ${tinta}` },
      },
      lista: { borda: semBorda, imagem: contorno(NA_LISTA, [Math.min(18, canto[0]), Math.min(12, canto[1])], tinta, nota, Math.min(3, px * 0.7), [0.7, 0.5]) },
    }),
  };
};
