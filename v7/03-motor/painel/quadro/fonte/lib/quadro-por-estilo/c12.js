// Giz colorido, no quadro (da Comunidade, sobre Quadro negro). A marca é o contorno contínuo de giz da cor do galho: miolo cheio e pó só na
// beira, sobre cartão liso. Embaixo do nome da coluna, o mesmo giz na cor da ideia central, branco de fábrica, como o traço dela no mapa.
import { avivar, contraste, distancia, legivel, misturar } from './pecas.js';

const uri = (l, a, miolo) => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" ${l}${a}>${miolo}</svg>`)}")`;

// O pó: a beira do traço esfumada e vezes o grão. Perto do miolo ele fecha, longe rareia, e fora do traço não há nenhum.
const po = (cor, area) => `<filter id="g" ${area} color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".6" numOctaves="2" seed="7" result="n"/><feGaussianBlur in="SourceAlpha" stdDeviation="1" result="b"/><feComposite in="b" in2="n" operator="arithmetic" k1="1"/><feComponentTransfer result="p"><feFuncA type="linear" slope="5" intercept="-1.1"/></feComponentTransfer><feFlood flood-color="${cor}" flood-opacity=".6"/><feComposite in2="p" operator="in"/></filter>`;
const PO = 1.5; // quanto o traço que vira pó é mais largo que o miolo

// O contorno do cartão, numa camada que começa 3 px para fora da borda de dentro. Sem `viewBox`, para o grão não esticar com o cartão.
// `solto` desenha também o miolo: é o cartão que não tem borda própria.
const contorno = (cor, px, raio, solto) => {
  const m = solto ? 3 + px / 2 : 3 - px / 2;
  const ret = (w, mais) => `<rect x="${m}" y="${m}" rx="${raio - px / 2}" style="width:calc(100% - ${2 * m}px);height:calc(100% - ${2 * m}px)" fill="none" stroke="${cor}" stroke-width="${w}"${mais}/>`;
  return `${uri('width="100%" ', 'height="100%"', `${po(cor, 'x="-2%" y="-10%" width="104%" height="120%"')}${ret(px + PO, ' filter="url(#g)"')}${solto ? ret(px, '') : ''}`)} 0 0/100% 100% no-repeat`;
};

// O traço embaixo dos nomes, de `x0` a `x`, com o tracejado e a ponta que a pessoa puser na linha do mapa. O tracejado tem um número inteiro de
// traços: começa e acaba num cheio. Na coluna recolhida a imagem se espreme em 30 px: ali são dois traços, e a ponta, que viraria um risquinho em pé, sai.
const PONTAS = { dot: (x, y, px) => `M${x - 1.5} ${y}h.01`, arrow: (x, y) => `M${x - 6} ${y - 2.8}L${x} ${y}L${x - 6} ${y + 2.2}` };
const risco = (cor, px, { dash, tip }, l, x0, meio, [x, y], lugar) => {
  const [cheio, folga, todo] = [5 + 2 * px, 4 + 1.5 * px, x - x0];
  const n = Math.max(2, Math.round((todo + folga) / (cheio + folga)));
  const vao = ((4 + px / 2) * l) / 30; // o da recolhida, na medida da imagem aberta
  const estreita = `<style>@media(max-width:60px){.t{stroke-dasharray:${dash ? `${(todo - vao) / 2} ${vao}` : 'none'}}.p{display:none}}</style>`;
  const pena = (w, mais) => `<g fill="none" stroke="${cor}" stroke-linecap="round" stroke-linejoin="round"${mais}><path class="t" d="M${x0} ${meio} ${x} ${y}" stroke-width="${w}"${dash ? ` stroke-dasharray="${cheio} ${(todo - n * cheio) / (n - 1)}"` : ''}/>${PONTAS[tip] ? `<path class="p" d="${PONTAS[tip](x, y, px)}" stroke-width="${tip === 'dot' ? w + 2.5 : w}"/>` : ''}</g>`;
  return `${uri(`width="${l}" height="8" `, `viewBox="0 0 ${l} 8" preserveAspectRatio="none"`, `${dash || PONTAS[tip] ? estreita : ''}${po(cor, `filterUnits="userSpaceOnUse" x="0" y="0" width="${l}" height="8"`)}${pena(px + PO, ' filter="url(#g)"')}${pena(px, '')}`)} ${lugar} 8px no-repeat`;
};

const DE_MAO = ['caveat', 'kalam', 'patrick', 'amatic', 'marker', 'quill'];

export const receita = ({ S, cor, base }) => {
  const giz = S.text.color;
  const semCaixa = S.box.fill === 'none';
  const cartao = semCaixa ? misturar(base.area.fundo, giz, 0.03) : base.cartao.fundo;
  const chao = base.cabecalho.fundo || base.coluna.fundo;
  // No fundo ou no cartão claro que a pessoa puser, o giz some: título, nome e traço viram carvão, e não o cinza no limite da leitura.
  const carvao = (c, fundo) => (contraste(c, fundo) < 3 ? legivel(c, [fundo], 8) : null);
  const tinta = carvao(giz, cartao);
  const tintaDoNome = carvao(S.root.fg, chao);

  // A cor do galho inteira; se as linhas do mapa deixam de ser por galho, a cor delas. No fundo claro, aviva em vez de virar terra.
  const doMapa = S.line.mode === 'branch' ? cor : base.cabecalho.linha;
  // O cartão que já se destaca da coluna pela própria cor só pede o giz visível contra ela.
  const traco = avivar(doMapa, contraste(cartao, base.coluna.fundo) >= 3 ? [base.coluna.fundo] : [base.coluna.fundo, cartao], 3);
  const grossura = base.cabecalho.espessura; // a da linha do mapa: 2 px de fábrica
  const miolo = Math.max(1, grossura * 0.75);
  const raio = Math.min(22, Math.max(9, S.box.radius || 12));

  // A caixa que a pessoa escolheu fica como é, com a borda dela, e o giz a contorna. A que tem desenho próprio (balão, rabisco,
  // marca-texto) ou borda tracejada dispensa o giz: contínuo, o pó taparia os vãos.
  const lisa = ['solid', 'outline'].includes(S.box.fill);
  const comBorda = S.box.border > 0; // a dela, e não o fio que a base põe no cartão da cor da coluna
  const giza = semCaixa ? (['dashed', 'dotted'].includes(base.cartao.traco) ? null : contorno(traco, miolo, raio)) : !lisa ? null
    : !comBorda ? contorno(traco, miolo, raio, true) : base.cartao.traco === 'solid' ? contorno(base.cartao.borda, base.cartao.espessura, raio) : null;

  // Com o mouse, o cartão vai para longe da letra: mais claro, o vermelho do atraso deixaria de se ler. Sem para onde ir, vai um pouco para perto dela.
  const letra = tinta || base.titulo.cor;
  const longe = misturar(cartao, contraste(letra, '#000000') > contraste(letra, '#ffffff') ? '#000000' : '#ffffff', 0.15);
  const fundoMouse = distancia(longe, cartao) >= 0.03 ? longe : misturar(cartao, letra, 0.1);

  // A Caveat tem as minúsculas baixas: pede mais corpo que as outras letras. Trocada a letra, valem as medidas da nova. No nome, 22 px: com
  // 24, "Aguardando aprovação" já se cortava ao lado do aviso de limite.
  const nomeCaveat = base.nome.fonte === 'caveat';
  const tituloCaveat = base.titulo.fonte === 'caveat';
  // No tamanho em que a tela o mostra (até 28, de meio em meio px), a linha cai em px inteiro. Com menos de 1,25, sem a Caveat, o acento da
  // quarta linha aparecia embaixo da terceira.
  const corpo = Math.min(28, Math.round((base.titulo.tamanho * 20) / 9) / 2);
  const doNome = tintaDoNome || S.root.fg; // o traço muda de cor onde o nome muda: 4,5:1, e não 3:1
  return {
    coluna: { padrao: 'none', ...(tintaDoNome && !base.cabecalho.fundo && { texto: tintaDoNome }) },
    cabecalho: {
      ...(tintaDoNome && { texto: tintaDoNome }),
      espessura: S.line.width / 1000, // some da tela, mas acompanha a linha da pessoa: quem a desenha é `sinal`
      // De uma beira à outra dos cartões, com 2 px de sobra na imagem para o pó. `bottom 0` é o que faz a base tirá-lo enquanto se escreve o nome, e a 4 px do pé ele cai numa linha só de
      // pontos da tela também na prévia do painel, que o reduz a 40%: um pouco mais acima ou abaixo, sairia pontilhado.
      sinal: { imagem: risco(legivel(doNome, [chao], 4.5), grossura, S.line, 266, 2 + grossura / 2, '4.5C42 4 86 4.5 134 4.2S218 4', [264 - grossura / 2, 4.4], 'center bottom 0px/calc(100% - 14px)') },
    },
    nome: nomeCaveat ? { tamanho: (base.nome.tamanho * 11) / 9 } : {},
    cartao: { raio, fundoMouse, ...(semCaixa && { fundo: cartao, borda: traco, espessura: miolo }) },
    titulo: { ...(tinta && { cor: tinta }), ...(tituloCaveat && { tamanho: corpo, altura: Math.ceil(corpo * 1.25) / corpo }) },
    dados: { cor: misturar(letra, cartao, 0.18), ...(DE_MAO.includes(S.text.font) && { fonte: 'patrick', tamanho: 13 }) },
    lista: {
      ...(semCaixa && { fundo: cartao, borda: misturar(traco, cartao, 0.15) }),
      // Começa onde começa "Título".
      regua: risco(legivel(doNome, [base.area.fundo], 4.5), grossura * 0.75, S.line, 1372, grossura * 0.375, '4.8C180 3.6 360 5.4 620 4.4S1080 3.6', [1372 - grossura * 0.375, 4.6], '50% 100%/calc(100% - 28px)'),
    },
    // Sem giz no cartão sem caixa, o sinal vazio mantém o cartão liso: sem ele, a base poria a malha do Quadro negro atrás do texto.
    ...(giza ? { sinal: { depois: { margem: '-3px', fundo: giza, alterna: true } } } : semCaixa && { sinal: {} }),
  };
};
