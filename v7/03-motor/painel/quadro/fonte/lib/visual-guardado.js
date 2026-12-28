import { COMMUNITY, FONTS, STYLE_ORDER } from './styles.js';

const tem = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const objeto = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const escolhas = (...valores) => (v) => valores.includes(v);
const numero = (min, max) => (v) => Number.isFinite(v) && v >= min && v <= max;
const simNao = (v) => typeof v === 'boolean';
const fonte = (v) => typeof v === 'string' && tem(FONTS, v);
const componente = '[+-]?(?:[0-9]+(?:\\.[0-9]+)?|\\.[0-9]+)%?';
const rgb = new RegExp('^rgba?\\(\\s*' + componente + '(?:\\s*,\\s*' + componente + '){2,3}\\s*\\)$', 'i');
const moderna = new RegExp('^(?:rgb|rgba|hsl|hsla|oklch)\\(\\s*' + componente + '(?:\\s+' + componente + '){2}(?:\\s*/\\s*' + componente + ')?\\s*\\)$', 'i');
export const corSegura = (v) => typeof v === 'string' && v.length <= 85 &&
  (/^#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(v) || rgb.test(v) || moderna.test(v));
const cor = (v) => corSegura(v) || v === 'transparent';
const corGalho = (v) => cor(v) || v === 'branch';
const talvez = (regra) => (v) => v === null || regra(v);

const CAMPOS = {
  bg: { color: cor, patternColor: cor, pattern: escolhas('none', 'dots', 'grid', 'lines', 'paper', 'noise', 'halftone', 'blueprint', 'squared', 'ruled', 'kraft') },
  line: {
    mode: escolhas('mono', 'branch', 'node', 'fixed'), color: cor, width: numero(0.1, 12), taper: simNao, dash: simNao, glow: simNao,
    shape: escolhas('curve', 's', 'straight', 'elbow', 'ortho', 'round', 'arc', 'hand', 'marker', 'quill', 'fatarrow'),
    tip: escolhas('none', 'dot', 'arrow'), shade: numero(0, 1),
  },
  box: {
    fill: escolhas('solid', 'outline', 'none', 'underline', 'highlight', 'watercolor', 'balloon', 'doodle', 'wavy', 'sketch'),
    bgColor: corGalho, borderColor: corGalho, radius: numero(0, 999), border: numero(0, 12), fit: simNao,
    borderStyle: escolhas('solid', 'dashed', 'double', 'hand'), shadow: escolhas('none', 'soft', 'hard', 'glow', 'paper'),
    textAlign: escolhas('left', 'center', 'right'),
  },
  text: {
    font: fonte, font1: talvez(fonte), size: numero(8, 72), size1: talvez(numero(8, 72)),
    weight: numero(100, 900), weight1: talvez(numero(100, 900)), caps: simNao, color: cor, muted: cor,
  },
  root: { bg: cor, fg: cor, radius: numero(0, 999), font: talvez(fonte), size: numero(8, 72), weight: numero(100, 900), shape: escolhas('box', 'pill', 'none', 'circle', 'oval') },
  types: { on: simNao, step: cor, stepBd: cor, stepFg: cor, example: cor, exampleBd: cor, proof: cor, proofBd: cor, substep: cor },
  ind: { stepNo: simNao, icons: simNao, aiDots: simNao, counts: simNao },
  ui: { dark: simNao, sel: cor },
  badge: { kind: escolhas('block', 'circle', 'hand', 'mono', 'stamp', 'pill', 'bracket', 'pen', 'caps') },
};

const idBase = (v) => v === 'manuscrito' ? 'pena' : STYLE_ORDER.includes(v) ? v : null;
export const nomeVisual = (v) => typeof v === 'string' ? v.trim().slice(0, 180) : '';

// Só campos válidos do editor. Copia cada seção para servir também à duplicação.
export function visualGuardado(v) {
  if (typeof v === 'string') return idBase(v);
  if (!objeto(v)) return null;
  const base = idBase(v.base ?? 'grafite');
  if (!base) return null;
  const limpo = { base };
  const origem = COMMUNITY.find((c) => c.id === v.origemDesign && c.visual.base === base);
  if (origem) limpo.origemDesign = origem.id;
  for (const [grupo, regras] of Object.entries(CAMPOS)) {
    if (!objeto(v[grupo])) continue;
    const ajustes = {};
    for (const [chave, aceita] of Object.entries(regras)) {
      if (tem(v[grupo], chave) && aceita(v[grupo][chave])) ajustes[chave] = v[grupo][chave];
    }
    if (Object.keys(ajustes).length) limpo[grupo] = ajustes;
  }
  if (Array.isArray(v.palette) && v.palette.length > 0 && v.palette.length <= 24 && v.palette.every(corSegura)) limpo.palette = [...v.palette];
  if (escolhas('clean', 'paint', 'chalk', 'terminal', 'comic', 'brutal', 'paper', 'neon', 'notebook', 'ink', 'quill', 'doodle', 'sketch')(v.family)) limpo.family = v.family;
  return limpo;
}

export function camposDoVisual(item) {
  const visual = visualGuardado(item?.visual);
  if (!visual) return {};
  const visualNome = nomeVisual(item.visualNome);
  return visualNome ? { visual, visualNome } : { visual };
}

export function assinaturaVisual(visual) {
  const v = visualGuardado(visual);
  if (v && typeof v === 'object' && Object.keys(v).length === 1) return JSON.stringify(v.base);
  return JSON.stringify(v);
}

export function mudarVisualDoQuadro(quadro, novoVisual, novoNome) {
  const campos = camposDoVisual({ visual: novoVisual, visualNome: novoNome });
  if (assinaturaVisual(quadro.visual) === assinaturaVisual(campos.visual) && quadro.visualNome === campos.visualNome) return quadro;
  const { visual, visualNome, ...resto } = quadro;
  return { ...resto, ...campos };
}
