// Diário de campo, no quadro (da Comunidade, sobre Livro). A marca é a linha de campo do mapa: dois trechos quase retos que se encontram num
// solavanco, sempre na mesma grossura, como quem anota de pé. Ela fica no pé de cada coisa: do nome da coluna, do cartão e da linha da Lista.
import { claridade, comAlfa, legivel, misturar } from './pecas.js';

const svg = (caixa, ajuste, miolo) => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${caixa}" preserveAspectRatio="${ajuste}">${miolo}</svg>`)}")`;
const traco = (d, cor, px, mais = '') => `<path d="${d}" fill="none" stroke="${cor}" stroke-width="${px}" stroke-linejoin="round" ${mais}/>`;
// O solavanco cai a 60% da largura; na Lista, a 37%, no vão entre "Título" e "Coluna": separa o que a pessoa escreveu dos dados.
const DO_NOME = 'M0 5Q84 4.7 157 1.9C161 1.7 162 6 167 6Q214 5.9 262 4.9'; // na largura da coluna aberta, 262 px: de beira a beira dos cartões
const DO_CARTAO = 'M.3 3.5Q32 3.4 60 1.5C61.5 1.4 61.6 4.5 63.4 4.5Q82 4.5 99.7 4.2'; // os trechos longos correm no meio do pixel: nítidos também na tela comum
const DA_LISTA = 'M0 3.4Q18 3.2 36.4 1.3C36.8 1.2 37 4.2 37.4 4.2Q68 4.1 100 3.4';
const DA_PREVIA = 'M0 3.5H17L18 4.5H30';

export const receita = ({ S, cor, base }) => {
  const papel = base.area.fundo;
  const semCaixa = S.box.fill === 'underline'; // se a pessoa deu caixa às ideias, o cartão e a Lista são os dela
  const folha = base.cartao.fundo;
  const tinta = base.titulo.cor;
  const aMao = S.line.shape === 'hand';
  const daLinha = legivel(base.cabecalho.linha, [base.coluna.fundo, papel], 3); // a cor da linha do mapa, levada a aparecer no fundo que a pessoa puser
  // Sob a ideia, o mapa põe a linha na cor do texto ou, com uma cor por galho, na do galho.
  const doPe = S.line.mode === 'branch' ? cor : tinta;
  const grossura = Math.max(1, Math.min(3, S.box.border));
  // Estica com o cartão sem engrossar. Com outra forma de linha no mapa, a mesma linha sem o solavanco; tracejada, se a dele for.
  const risco = (d, c, px, mais = '') => traco(aMao ? d : 'M0 3.5H100', c, px, `vector-effect="non-scaling-stroke"${S.line.dash ? ' stroke-dasharray="6 4"' : ''}${mais}${px > 1.5 ? ` transform="translate(0 ${1.5 - px / 2})"` : ''}`);
  const altura = (px) => (px > 1.5 ? 6 : 5); // a linha que a pessoa engrossa cresce para cima: em 5 px o trecho de baixo saía cortado
  const deitada = (d, c, px = grossura) => svg(`100 ${altura(px)}`, 'none', risco(d, c, px));
  // Na Lista do celular, de uns 300 px, o desenho largo viraria um dente: ali entra o do cartão. A largura que conta é a da própria imagem.
  const naLista = (c) => svg(`100 ${altura(grossura)}`, 'none', `<style>.b{display:none}@media(max-width:600px){.a{display:none}.b{display:inline}}</style>${risco(DA_LISTA, c, grossura, ' class="a"')}${risco(DO_CARTAO, c, grossura, ' class="b"')}`);
  const e = Math.min(3, base.cabecalho.espessura + 0.5); // 1,5 px, e mais se a pessoa engrossar a linha
  const alto = 5.5 + e;
  // a textura do papel também dentro da linha da Lista: a linha lisa a deixava em tiras, só nos vãos e nas margens
  const grao = S.bg.pattern === 'paper' ? `,radial-gradient(${S.bg.patternColor} .6px,transparent .8px) 0 0/7px 7px,radial-gradient(${S.bg.patternColor} .5px,transparent .7px) 0 0/11px 11px` : '';
  return {
    coluna: { padrao: 'none' }, // a textura fica no fundo da tela: nos vãos de 8 px ela parecia sujeira
    ...(aMao && !S.line.dash && S.line.tip === 'none' && !base.cabecalho.fundo && {
      cabecalho: {
        espessura: S.line.width / 1000, // a régua da fórmula some e a linha de campo toma o lugar dela; não é 0 para seguir a grossura que a pessoa puser
        // A recolhida, de 26 px, mostra só o começo do desenho, que é quase reto. O "0px" é a forma que a base lê para tirá-lo de trás do campo ao renomear.
        sinal: { imagem: `${svg(`262 ${alto}`, 'xMinYMax slice', traco(DO_NOME, daLinha, e, `transform="translate(0 ${(e - 1.5) / 2})"`))} center bottom 0px/calc(100% - 2*var(--q-margem)) ${alto}px no-repeat` },
      },
    }),
    nome: { tamanho: base.nome.tamanho + 3 }, // 17 px: no mapa, a ideia central é bem maior que as ideias
    titulo: { peso: S.text.weight, altura: 1.5 }, // 14 px em linhas de 21; o peso é o do mapa, porque quem destaca é o nome da coluna
    dados: {
      etiqueta: misturar(papel, tinta, 0.05), etiquetaTexto: misturar(folha, tinta, 0.84), // o bege da pílula do mapa; a menor letra do cartão, mais escura que o prazo
      circulo: misturar(papel, tinta, 0.18), circuloTexto: tinta, // o par do mapa: bege com letra escura
      botao: daLinha, botaoTexto: folha,
    },
    ...(semCaixa && {
      ...(claridade(folha) > 0.6 && {
        // a folha que se pega clareia e sobe um pouco: na cor do papel, ela recuava para a coluna
        cartao: { fundoMouse: '#ffffff', sombraMouse: `0 1px 2px ${comAlfa(tinta, 0.1)},0 4px 12px ${comAlfa(tinta, 0.16)}` },
      }),
      lista: {
        fundo: papel, borda: papel, fundoMouse: folha,
        imagem: `${naLista(legivel(misturar(papel, doPe, 0.62), [papel], 3))} center bottom 2px/calc(100% - 28px) ${altura(grossura)}px no-repeat${grao}`, // mais clara que a do cartão: são onze seguidas
        regua: `${deitada(DA_LISTA, daLinha, e)} center bottom/calc(100% - 28px) ${altura(e)}px no-repeat`,
      },
      sinal: {
        linha: '0 solid transparent', // não se vê: só pede à base os 6 px que soltam a linha de campo do "p" e do "g" no cartão que tem só o título
        // Espelha num cartão a cada três: com o solavanco sempre no mesmo lugar, a coluna parecia carimbada. Fora de `imagem`, não entra no campo do novo cartão.
        depois: { margem: 'auto 12px 4px', altura: `${altura(grossura)}px`, fundo: `${deitada(DO_CARTAO, legivel(misturar(folha, doPe, 0.75), [folha], 3))} center/100% 100% no-repeat`, alterna: true },
        // começa com o risco do título e é mais clara que ele: em 9 px de altura, a linha escura mostrava degraus de escada
        previa: { imagem: `${svg('30 5', 'none', traco(aMao ? DA_PREVIA : 'M0 4.5H30', legivel(misturar(folha, doPe, 0.6), [folha], 3), 1, 'vector-effect="non-scaling-stroke"'))} center bottom 1px/calc(100% - 8px) 5px no-repeat` },
      },
    }),
  };
};
