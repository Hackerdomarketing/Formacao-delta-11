// As peças que a fórmula (../estilo-quadro.js) e os arquivos de estilo usam: contas de cor e sinais prontos.
// Toda cor entra em qualquer formato que o editor guarda (hex, rgb, hsl, oklch) e sai em hex, já opaca.

const limitar = (v, a, b) => Math.min(b, Math.max(a, v));
const numeros = (t) => t.slice(t.indexOf('(') + 1, -1).split(/[\s,/]+/).filter(Boolean);
const fracao = (v, inteiro) => (v.endsWith('%') ? parseFloat(v) / 100 : parseFloat(v) / inteiro);
const paraLinear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const deLinear = (v) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);

function deOklab([L, a, b]) {
  const [l, m, s] = [L + 0.3963377774 * a + 0.2158037573 * b, L - 0.1055613458 * a - 0.0638541728 * b, L - 0.0894841775 * a - 1.291485548 * b].map((v) => v ** 3);
  return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s]
    .map((v) => limitar(deLinear(limitar(v, 0, 1)), 0, 1));
}
function paraOklab([r0, g0, b0]) {
  const [r, g, b] = [r0, g0, b0].map(paraLinear);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}

/** [r, g, b, opacidade], de 0 a 1; `null` quando não é uma cor. */
export function ler(cor) {
  if (typeof cor !== 'string') return null;
  const t = cor.trim().toLowerCase();
  if (t === 'transparent') return [0, 0, 0, 0];
  const hex = /^#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/.exec(t)?.[1];
  let lida = null;
  if (hex) {
    const pares = hex.length < 6 ? [...hex].map((c) => c + c) : hex.match(/../g);
    lida = pares.map((p) => parseInt(p, 16) / 255);
  } else if (/^(rgba?|hsla?|oklch)\(.*\)$/.test(t)) {
    const [x, y, z, o = '1'] = numeros(t);
    if (z === undefined) return null;
    if (t.startsWith('rgb')) lida = [fracao(x, 255), fracao(y, 255), fracao(z, 255)];
    else if (t.startsWith('oklch')) {
      const c = y.endsWith('%') ? parseFloat(y) * 0.004 : parseFloat(y);
      const h = (parseFloat(z) * Math.PI) / 180;
      lida = deOklab([fracao(x, 1), c * Math.cos(h), c * Math.sin(h)]);
    } else {
      const [h, s, l] = [((parseFloat(x) % 360) + 360) % 360, fracao(y, 100), fracao(z, 100)];
      const canal = (n) => { const k = (n + h / 30) % 12; return l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1)); };
      lida = [canal(0), canal(8), canal(4)];
    }
    lida.push(fracao(o, 1));
  }
  if (!lida || lida.some((v) => !Number.isFinite(v))) return null;
  return [...lida.slice(0, 3), lida[3] ?? 1].map((v) => limitar(v, 0, 1));
}
const hexDe = (c) => '#' + c.slice(0, 3).map((v) => Math.round(limitar(v, 0, 1) * 255).toString(16).padStart(2, '0')).join('');

/** A cor como aparece por cima de um fundo opaco (resolve a transparência). */
export function sobre(cor, fundo) {
  const c = ler(cor); const f = ler(fundo) || [1, 1, 1, 1];
  if (!c) return hexDe(f);
  return hexDe([0, 1, 2].map((i) => c[i] * c[3] + f[i] * (1 - c[3])));
}
/** A mesma cor com transparência, para sombra e brilho. */
export function comAlfa(cor, opacidade) {
  const c = ler(cor) || [0, 0, 0, 1];
  return `rgba(${c.slice(0, 3).map((v) => Math.round(v * 255)).join(',')},${opacidade})`;
}
/** `parte` (0 a 1) de `outra` dentro de `cor`. */
export function misturar(cor, outra, parte) {
  const [a, b] = [paraOklab(ler(cor) || [1, 1, 1]), paraOklab(ler(outra) || [1, 1, 1])];
  return hexDe(deOklab(a.map((v, i) => v + (b[i] - v) * parte)));
}
/** Muda só a claridade (-1 a 1) e, se pedido, a força da cor: o papel escurece sem virar cinza. */
export function tom(cor, claridade, forca = 1) {
  const lida = ler(cor) || [1, 1, 1]; const [L, a, b] = paraOklab(lida);
  const em = (l) => hexDe(deOklab([limitar(l, 0, 1), a * forca, b * forca]));
  // Perto do preto, um passo pequeno arredonda de volta para a mesma cor: ele cresce até a cor sair do lugar.
  let alvo = L + claridade; let c = em(alvo);
  if (claridade) for (const parada = hexDe(lida); c === parada && alvo > 0 && alvo < 1;) { alvo += claridade; c = em(alvo); }
  return c;
}
export const claridade = (cor) => paraOklab(ler(cor) || [1, 1, 1])[0];
export function viveza(cor) { const [, a, b] = paraOklab(ler(cor) || [1, 1, 1]); return Math.hypot(a, b); }
/** A direção da cor na roda, em graus (vermelho perto de 25, verde de 145, azul de 260). */
export function matiz(cor) { const [, a, b] = paraOklab(ler(cor) || [1, 1, 1]); return ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360; }
/** O quanto duas cores se distinguem a olho (0 a 1): claridade e tom juntos. */
export function distancia(a, b) { const [x, y] = [paraOklab(ler(a)), paraOklab(ler(b))]; return Math.hypot(...x.map((v, i) => v - y[i])); }
const luz = (cor) => { const [r, g, b] = (ler(cor) || [1, 1, 1]).map(paraLinear); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
export function contraste(a, b) { const [x, y] = [luz(a), luz(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); }
/** A cor pedida, levada ao claro ou ao escuro só o quanto falta para ler sobre todos os fundos. */
export function legivel(cor, fundos, minimo) {
  const pior = (c) => Math.min(...fundos.map((f) => contraste(c, f)));
  if (pior(cor) >= minimo) return cor;
  const alvo = pior('#ffffff') > pior('#000000') ? '#ffffff' : '#000000';
  for (let p = 0.04; p < 1; p += 0.04) { const c = misturar(cor, alvo, p); if (pior(c) >= minimo) return c; }
  return alvo;
}

/** Como `legivel`, sem perder a força da cor: o laranja clareia para laranja vivo, e não para salmão. */
export function avivar(cor, fundos, minimo) {
  const pior = (c) => Math.min(...fundos.map((f) => contraste(c, f)));
  const passo = pior('#ffffff') > pior('#000000') ? 0.02 : -0.02;
  for (let i = 0; i < 20; i++) { const c = tom(cor, passo * i); if (pior(c) >= minimo) return c; }
  return legivel(cor, fundos, minimo);
}

// ---------- os sinais prontos ----------
// Cada um devolve o grupo `sinal` inteiro da receita. `tintas` são as cores que passam por trás do texto: a fórmula confere a
// leitura também sobre elas. `folga` é quanto o desenho sai do cartão, à direita e embaixo, em px. `lista` é o mesmo sinal na linha
// da Lista, e `previa`, na miniatura.

/** Um traço que estica com o cartão sem engrossar. `d` é um caminho de SVG numa folha de 100 por 100. */
export const desenho = (d, cor, px, opacidade = 1) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none"><path d="${d}" fill="none" stroke="${cor}" stroke-opacity="${opacidade}" stroke-width="${px}" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>`,
)}") 0 0/100% 100% no-repeat`;

/** Linha embaixo do título (Livro, Editorial). */
export const sublinhado = (cor, px = 1) => ({ linha: `${px}px solid ${cor}` });
/** Para `lista.regua`: a linha embaixo dos nomes das colunas da Lista, do começo ao fim do texto (o recuo é 14 de cada lado). */
export const regua = (cor, px = 1) => `linear-gradient(${cor} 0 0) center bottom/calc(100% - 28px) ${px}px no-repeat`;
/** Marca-texto atrás de cada linha do título (Caderno). */
export const marcaTexto = (cor) => ({ marca: `linear-gradient(transparent 16%,${cor} 16% 90%,transparent 90%)`, tintas: [cor] });
/** Aguada de borda irregular, clara no meio e carregada na beira (Aquarela). `papel` é o fundo do cartão. */
export const mancha = (cor, papel) => {
  const [claro, medio] = [misturar(cor, papel, 0.62), misturar(cor, papel, 0.25)];
  const aguada = (em) => `radial-gradient(ellipse 85% 110% at ${em},${claro} 0%,${medio} 62%,${cor} 100%)`;
  return {
    antes: { margem: '3px 3px 4px 4px', fundo: aguada('38% 42%'), raio: '14% 20% 11% 6%/34% 40% 24% 15%', alterna: true },
    tintas: [cor],
    lista: `radial-gradient(ellipse 340px 90% at 120px 52%,${medio} 0%,${claro} 62%,transparent 100%)`,
    previa: { imagem: aguada('38% 42%') },
  };
};
/** Segunda passada da caneta: solta 3 px de dois lados, por dentro dos outros dois, e passa do ponto na emenda (Rabisco). */
export const segundoTraco = (cor, px = 1.2, contorno = 0) => ({
  depois: {
    margem: `${-3 - contorno}px 1px 2px ${-3 - contorno}px`, alterna: true,
    fundo: desenho('M2.4 26C1 15 1.6 3 8 1.8C32 .8 66 3.2 91 1.6C98 1.4 99.2 9 98.8 22C98 46 99.4 66 98.6 82C98.2 95 95 98.4 89 98.2C60 99.2 34 96.8 9 98.6C2.4 98.4 .8 91 1.2 78C2 56 .6 34 1.6 16C2.2 8 5 4.4 13 4.6', cor, px, 0.7),
  },
  previa: { sombra: `-1px -1px 0 0 ${comAlfa(cor, 0.5)}` },
});
/** Contorno à mão fora do lugar, como a cor que escapa do traço (Sketchnote). */
export const deslocado = (cor, px = 1.5, passo = 3) => ({
  depois: {
    margem: `${passo - 1}px ${-passo - 1}px ${-passo - 1}px ${passo - 1}px`, alterna: true,
    fundo: desenho('M.7 13C.7 4 2 2 5.4 1.8C34 1 67 2.6 95 1.6C98.6 1.6 99.2 4 99.1 11C98.7 38 99.4 64 99 87C99 95.6 98 98.2 94.6 98.2C64 97.4 34 99 5 98.2C1.6 98 .9 95.4 1 88C1.3 60 .6 32 1 7C1 4 .9 2.4 1.1 1', cor, px),
  },
  folga: [passo, passo],
  previa: { sombra: `1.5px 1.5px 0 -.5px var(--q-cartao),1.5px 1.5px 0 .5px ${cor}` },
});
/** Pó de giz (Quadro negro). */
export const giz = (cor) => ({ imagem: `radial-gradient(${comAlfa(cor, 0.1)} .7px,transparent 1px) 0 0/5px 5px,radial-gradient(${comAlfa(cor, 0.07)} .6px,transparent .9px) 2px 3px/9px 9px` });
/** Fibra de papel (Papel e pena). */
export const papel = (cor) => ({ imagem: `radial-gradient(${comAlfa(cor, 0.13)} .6px,transparent .8px) 0 0/7px 7px,radial-gradient(${comAlfa(cor, 0.1)} .5px,transparent .7px) 3px 4px/11px 11px` });
/** Papel-cartão listrado, preso com um pedaço de fita no alto (Mural de cartolina). */
export const fita = (cor = 'rgba(255,252,240,.62)') => ({
  imagem: 'repeating-linear-gradient(0deg,transparent 0 3px,rgba(255,255,255,.07) 3px 4px)',
  antes: { margem: '-5px auto auto calc(50% - 20px)', largura: '40px', altura: '10px', giro: 'rotate(-2deg)', alterna: true, fundo: `repeating-linear-gradient(90deg,rgba(255,255,255,.28) 0 4px,transparent 4px 8px),${cor}`, sombra: '0 1px 1px rgba(60,40,20,.16)' },
});
/** Rabicho de balão de fala, que abre o contorno de baixo do cartão (Mangá). */
export const balao = (borda, fundo, px) => {
  const [alto, y] = [px + 9, 1 + px / 2];
  const x = (lado) => lado + ((5 - lado) * y) / alto; // onde cada lado do rabicho cruza o meio do contorno
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="20" height="${alto + 3}"><path d="M2 0 5 ${alto} 17 0Z" fill="${fundo}"/><path d="M${x(2)} ${y} 5 ${alto} ${x(17)} ${y}" fill="none" stroke="${borda}" stroke-width="${px}" stroke-linejoin="round"/></svg>`;
  return { antes: { margem: `auto auto ${-(alto + 2)}px 20px`, largura: '20px', altura: `${alto + 3}px`, fundo: `url("data:image/svg+xml,${encodeURIComponent(svg)}") no-repeat` }, folga: [0, 5] };
};
