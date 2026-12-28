// Caderno, no quadro. A marca são as duas canetas do mapa: o marca-texto cheio atrás de cada linha do título e o canto azul-escuro que abraça
// o nome da coluna, como abraça a ideia central. O resto é a folha: colunas na cor do papel, com contornos na cor da pauta.
import { claridade, comAlfa, contraste, legivel, matiz, misturar, sobre, viveza } from './pecas.js';

// Um desenho cheio, numa folha de `l` por `a`, que estica com o lugar. `nota` são as escolhas da pessoa que não mudam o desenho, mas também
// não podem tirá-lo: a base refaz o que está igual ao de fábrica, e faria isso só nas colunas em que a cor não mudou.
const tracado = (l, a, d, cor, nota) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${l} ${a}" preserveAspectRatio="none"><desc>${nota}</desc><path d="${d}" fill="${cor}"/></svg>`,
)}") 0 0/100% 100% no-repeat`;

// O canto de caneta: desce fino pela esquerda, dobra, engrossa embaixo e sobe afinando à direita.
const DESCIDA = 'M0 0L.6 0C.8 40 1.6 74 4.6 89.4L8 89.4L8 98.8L5.2 98.8C1.4 80 .2 42 0 0Z';
const PUXADA = 'M0 4.4C30 4.6 72 4 100 .4C84 4.4 52 7.4 0 7.6Z';
// A passada do marca-texto, com as pontas e as beiras levemente tortas. Mais que isso, em linha curta viraria rabisco.
const PASSADA = 'M.5 19C32 15.5 68 18 99.3 14.5L100 87C70 90.5 34 88 0 91.5Z';

const DE_MAO = ['caveat', 'kalam', 'patrick', 'amatic', 'marker', 'quill'];
const semCor = (c) => viveza(c) < 0.04;
const graus = (a, b) => { const d = Math.abs(matiz(a) - matiz(b)); return Math.min(d, 360 - d); };

// A cor do marca-texto. Faixa de cor: a que a base casou com ela. Faixa cinza: o amarelo, primeiro galho do mapa, enquanto nenhuma outra
// faixa o pede; senão o pêssego, mais claro, porque cheio ele pesa e se confunde com o laranja da prioridade. As duas só trocam de lugar
// entre si, e por isso nenhuma se repete. Se a pessoa mudou uma delas na paleta, vale a escolha da base.
const daMarca = ({ S, cor, faixa, faixas }, papel) => {
  if (!faixa || !semCor(faixa)) return cor;
  const paleta = S.palette.map((c) => sobre(c, papel));
  const [amarelo, , , , pessego] = paleta;
  if (!pessego || Math.abs(matiz(pessego) - 60) > 15 || claridade(pessego) < 0.85) return cor;
  const outras = paleta.filter((c) => c !== amarelo && c !== pessego);
  const livre = Math.abs(matiz(amarelo) - 100) < 15 && !semCor(amarelo) && faixas.every((f) => semCor(f) || outras.some((o) => graus(f, o) < graus(f, amarelo)));
  const escolhida = !livre ? cor : cor === pessego ? amarelo : cor === amarelo ? pessego : cor;
  return escolhida === pessego ? misturar(pessego, '#ffffff', 0.3) : escolhida;
};

export const receita = (contexto) => {
  const { S, base } = contexto;
  const nota = [S.family, S.palette, S.line.color, S.root.bg].join(' ');
  // A mesma nota para as cores, que não têm onde levá-la: um fio de transparência, sempre abaixo de 1%, que não se vê.
  const fio = 1 - [...nota].reduce((t, c) => (t * 31 + c.charCodeAt(0)) % 997, 0) / 100000;
  const comNota = (cor) => comAlfa(cor, fio);

  const papel = base.area.fundo;
  const claro = claridade(papel) > 0.6;
  const pauta = sobre(S.bg.patternColor, papel);
  // Letra escura pede folha branca, também sobre o fundo escuro que a pessoa puser; com letra clara, o cartão é o da fórmula.
  const letraEscura = claridade(S.text.color) < 0.6;
  const folha = !letraEscura ? base.cartao.fundo : claro ? misturar(papel, '#ffffff', 0.9) : '#ffffff';
  const contorno = comNota(letraEscura ? pauta : misturar(folha, pauta, 0.35));

  // A marca cede na direção da folha até o título se ler sobre ela.
  // A tinta é a do mapa, e não a de `base`, que já vem corrigida para o cartão da fórmula: num fundo escuro, clara demais para a folha branca.
  const escrita = legivel(sobre(S.text.color, folha), [folha], 4.7);
  let marca = daMarca(contexto, papel);
  for (let i = 0; i < 40 && contraste(escrita, marca) < 4.7; i++) marca = misturar(marca, folha, 0.15);

  const comCanto = S.root.shape === 'none'; // com forma, a ideia central não tem o canto no mapa: o cabeçalho é o da fórmula
  // A cor da ideia central. Onde ela some no fundo que a pessoa puser, a caneta vira clara (ou escura), em vez de um cinza no limite da leitura.
  const daIdeia = sobre(S.root.fg, papel);
  const caneta = contraste(daIdeia, papel) >= 4.7 ? daIdeia : misturar(papel, claro ? '#000000' : '#ffffff', 0.88);
  const comMarca = S.box.fill === 'highlight'; // com outra caixa, o cartão e a Lista são os dela

  // Os dados são a mesma caneta, mais fraca, em letra de mão que se lê miúda. Se a pessoa troca a letra do mapa por uma de imprensa, a dos
  // dados volta a ser a da fórmula. A etiqueta é a tinta da pauta; em outra caixa, a da fórmula.
  const dados = {
    ...(DE_MAO.includes(S.text.font) && { fonte: 'patrick', tamanho: 13 }),
    cor: misturar(escrita, comMarca ? folha : base.cartao.fundo, 0.25),
    ...(comMarca && { etiqueta: misturar(folha, pauta, claridade(folha) > 0.6 ? 0.4 : 0.2), etiquetaTexto: misturar(escrita, folha, 0.2) }),
  };

  // A Caveat é miúda: 22 px no nome e 20 no título, como no mapa. A altura cai em pixel inteiro, para as passadas terem o mesmo passo.
  const titulo = Math.min(28, (base.titulo.tamanho * 20) / 18);
  return {
    coluna: { fundo: papel, borda: claro ? misturar(pauta, S.text.color, 0.12) : misturar(papel, pauta, 0.45), ...(comCanto && { texto: caneta }) },
    ...(comCanto && {
      cabecalho: {
        texto: caneta,
        espessura: -S.line.width, // fica 0: o canto toma o lugar da régua, também quando a pessoa engrossa a linha
        sinal: {
          antes: { margem: '9px auto 0 9px', largura: '8px', fundo: tracado(8, 100, DESCIDA, caneta, nota) },
          depois: { margem: 'auto 9px 0 15px', altura: '8px', fundo: tracado(100, 8, PUXADA, caneta, nota) },
        },
      },
    }),
    ...(base.nome.fonte === 'caveat' && { nome: { tamanho: Math.min(28, (base.nome.tamanho * 22) / 18) } }),
    titulo: { ...(comMarca && { cor: escrita }), ...(S.text.font === 'caveat' && { tamanho: titulo, altura: Math.round(titulo * 1.25) / titulo }) },
    dados,
    ...(comMarca && {
      cartao: {
        fundo: comNota(folha), borda: contorno, espessura: Math.max(1, S.box.border), fundoMouse: comNota(misturar(folha, marca, 0.16)),
        ...(S.box.shadow === 'none' && { sombra: 'none' }), // tinta sobre papel, como no mapa; a sombra que a pessoa escolher aparece
      },
      lista: { borda: contorno },
      sinal: { marca: tracado(100, 100, PASSADA, marca, nota), tintas: [marca] },
    }),
  };
};
