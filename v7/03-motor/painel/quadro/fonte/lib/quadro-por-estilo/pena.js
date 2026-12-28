// Papel e pena, no quadro. A marca é o traço de pena do mapa, que sai firme e termina num fio: embaixo do nome da coluna e de cada linha da
// Lista. O lacre de cera, a única cor do mapa além da tinta, é o círculo do responsável. O resto é papel de carta, sem textura no cartão.
import { claridade, legivel, misturar } from './pecas.js';

// `nota` são as escolhas da pessoa que não mudam o desenho, mas também não podem tirá-lo: a base refaz o que está igual ao de fábrica, e a nota
// o faz diferente. Sem ela, trocar só a paleta deixaria a coluna sem linha nenhuma, e trocar só a cor da linha traria a textura ao cartão.
const svg = (caixa, nota, miolo, ajuste = 'none') => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${caixa}" preserveAspectRatio="${ajuste}"><desc>${nota}</desc>${miolo}</svg>`)}")`;
// Traços cheios, numa folha de 100 por 10: a peça `desenho` tem a mesma espessura do começo ao fim, e pena não.
const DO_NOME = 'M0 6C12 3.8 30 4.2 52 5.8C70 6.9 86 7.4 100 7.2V8.7C86 9 70 9 52 8.8C30 8.4 12 9 0 10Z';
const DA_LISTA = 'M0 .6C22 1 50 5.2 100 7.2V10H0Z';

export const receita = ({ S, base, n }) => {
  const papel = base.area.fundo;
  const lacre = S.palette[1];
  const tinta = legivel(base.cabecalho.linha, [base.coluna.fundo, papel], 3); // a cor da linha do mapa, levada a aparecer no fundo que a pessoa puser
  // Vale enquanto a linha do mapa é a de pena e contínua, e a ideia central não tem forma. Se a pessoa mudou isso, a linha é a da fórmula.
  const comPena = S.line.shape === 'quill' && !S.line.dash && S.root.shape === 'none';
  const semCaixa = S.box.fill === 'none'; // se a pessoa deu caixa às ideias, o cartão e a Lista são os dela
  const claro = claridade(papel) > 0.6;
  const folha = (branco, toque = 0.01) => misturar(misturar(papel, '#ffffff', branco), base.titulo.cor, toque); // o toque de tinta, que não se vê, mantém a folha quando só a cor do texto muda
  const daLista = legivel(misturar(papel, tinta, 0.45), [papel], 2); // mais claro que o título, que tem letra fina: o traço só separa as linhas
  // a textura do papel também dentro da linha da Lista: a linha lisa a deixava em tiras, só nos vãos e nas margens
  const grao = S.bg.pattern === 'paper' ? `,radial-gradient(${S.bg.patternColor} .6px,transparent .8px) 0 0/7px 7px,radial-gradient(${S.bg.patternColor} .5px,transparent .7px) 0 0/11px 11px` : '';
  const alto = Math.min(9, Math.max(5, S.line.width * 2.5)); // a altura do traço do nome: 6 px, e mais se a pessoa engrossar a linha
  // O acento da maiúscula sobe acima da linha: com menos que isto, o da quarta linha do título aparece embaixo da terceira. Em px inteiros, com folga para o arredondamento.
  const corpo = Math.round(base.titulo.tamanho * 2) / 2;
  const { imagem: _textura, ...semTextura } = base.sinal;
  return {
    coluna: { padrao: 'none' }, // a letra fina é cheia de pingos e cedilhas: pontos atrás dela sujam a leitura
    ...(comPena && {
      cabecalho: {
        espessura: S.line.width / 1000, // a régua da fórmula some e o traço toma o lugar dela; não é 0 para seguir a grossura que a pessoa puser
        // Folha do tamanho do traço na coluna aberta (262 px). A recolhida, de 26, mostra só o começo dele: espremido inteiro, virava um borrão.
        sinal: { imagem: `${svg(`262 ${alto}`, `${S.palette} ${S.root.bg}`, `<path transform="scale(2.62 ${alto / 10})" d="${DO_NOME}" fill="${tinta}"/>`, 'xMinYMax slice')} center bottom/calc(100% - 2*var(--q-margem)) ${alto}px no-repeat` },
      },
    }),
    titulo: { altura: S.text.font === 'quill' ? Math.min(2.2, (Math.ceil(corpo * 2.13) + 0.01) / corpo) : base.titulo.altura },
    nome: { tamanho: Math.max(base.nome.tamanho, Math.min(16, base.nome.tamanho * 1.07)) }, // 16 px; mais que isso, o pé do "f" encosta no traço
    dados: {
      fonte: 'lora', tamanho: 12, circulo: lacre, botao: tinta,
      etiquetaTexto: misturar(semCaixa ? papel : base.cartao.fundo, base.titulo.cor, 0.84), // a menor letra do cartão: mais escura que o prazo, mais clara que o título
    },
    sinal: semTextura,
    ...(semCaixa && {
      ...(claro && { cartao: { fundo: folha(0.41), fundoMouse: folha(0.7) } }),
      // Sem caixa: o traço vai do começo ao fim do texto (o recuo da linha é 14 de cada lado) e clareia no fim; 2 px acima do pé, para não encostar
      // no contorno que o mouse acende.
      lista: {
        fundo: claro ? folha(0.015, 0.005) : papel, borda: papel, // a cor do papel, com o toque de tinta
        imagem: `${svg('100 10', '', `<linearGradient id="t"><stop offset=".35" stop-color="${daLista}"/><stop offset="1" stop-color="${daLista}" stop-opacity=".3"/></linearGradient><path d="${DA_LISTA}" fill="url(#t)"/>`)} center bottom 2px/calc(100% - 28px) 2px no-repeat${grao}`,
      },
      // Na prévia, o lacre só nos cartões da coluna do meio: em todos, parecia aviso de coisa por ler. Nas outras vai a folha vazia, só com a nota:
      // sem ela, ao trocar a linha ou a paleta, a textura voltava aos cartões dessas colunas e não aos da do meio.
      sinal: { previa: { imagem: `${svg('4 4', `${S.line.color} ${S.palette}`, lacre && n === 1 ? `<circle cx="2" cy="2" r="1.9" fill="${lacre}"/>` : '')} right 3px bottom 2px/4px 4px no-repeat` } },
    }),
  };
};
