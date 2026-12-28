// Estilos visuais do mapa. Cada estilo é um pacote completo: fundo, linhas, caixas, texto, cores por tipo.
// Um estilo do mapa pode ser um id (string) ou { base: id, ...ajustes }.
export const FONTS = {
  geist: { label: 'Geist', css: "'Geist', system-ui, sans-serif" },
  inter: { label: 'Inter Tight', css: "'Inter Tight', 'Geist', system-ui, sans-serif" },
  work: { label: 'Work Sans', css: "'Work Sans', 'Geist', system-ui, sans-serif" },
  nunito: { label: 'Nunito', css: "'Nunito', 'Geist', system-ui, sans-serif" },
  grotesk: { label: 'Space Grotesk', css: "'Space Grotesk', 'Geist', system-ui, sans-serif" },
  serif: { label: 'Source Serif', css: "'Source Serif 4', Georgia, serif" },
  lora: { label: 'Lora', css: "'Lora', Georgia, serif" },
  playfair: { label: 'Playfair Display', css: "'Playfair Display', Georgia, serif" },
  mono: { label: 'Geist Mono', css: "'Geist Mono', ui-monospace, monospace" },
  jet: { label: 'JetBrains Mono', css: "'JetBrains Mono', ui-monospace, monospace" },
  caveat: { label: 'Caveat', css: "'Caveat', cursive" },
  bangers: { label: 'Bangers', css: "'Bangers', Impact, sans-serif" },
  quill: { label: 'Homemade Apple', css: "'Homemade Apple', cursive" },
  kalam: { label: 'Kalam', css: "'Kalam', cursive" },
  patrick: { label: 'Patrick Hand', css: "'Patrick Hand', cursive" },
  marker: { label: 'Permanent Marker', css: "'Permanent Marker', cursive" },
  amatic: { label: 'Amatic SC', css: "'Amatic SC', cursive" },
};
export const FONT_LINK = 'https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600;700&family=Work+Sans:wght@400;500;600&family=Nunito:wght@500;600;700;800&family=Space+Grotesk:wght@500;700&family=Source+Serif+4:ital,wght@0,400;0,600;1,400&family=Lora:wght@400;600&family=Playfair+Display:wght@600;800&family=JetBrains+Mono:wght@400;600&family=Caveat:wght@500;700&family=Bangers&family=Homemade+Apple&family=Kalam:wght@400;700&family=Patrick+Hand&family=Permanent+Marker&family=Amatic+SC:wght@400;700&display=swap';

// Campos:
// bg { color, pattern: none|dots|grid|lines|paper|noise|blueprint, patternColor }
// line { mode: mono|branch|node, color, width, taper, shape: curve|straight|ortho|hand, dash, glow, tip }
// box { fill: solid|outline|none|underline|highlight, radius, border, borderStyle: solid|double|hand|dashed, shadow: none|soft|hard|glow, textAlign }
// text { font, size, weight, caps, color, muted }
// root { bg, fg, radius, font, size, shape: box|pill|circle|none }
// types { on: bool, step, example, proof, substep }  (cores de tipo)
// palette [..] cores por galho quando line.mode==='branch'
const PAL_VIVID = ['oklch(0.6 0.18 257)', 'oklch(0.64 0.17 35)', 'oklch(0.6 0.15 155)', 'oklch(0.58 0.18 305)', 'oklch(0.7 0.15 75)', 'oklch(0.6 0.12 205)'];
const PAL_PASTEL = ['oklch(0.82 0.08 300)', 'oklch(0.85 0.08 40)', 'oklch(0.85 0.08 160)', 'oklch(0.85 0.07 230)', 'oklch(0.88 0.08 90)', 'oklch(0.84 0.08 350)'];
const PAL_NEON = ['oklch(0.85 0.17 195)', 'oklch(0.72 0.28 330)', 'oklch(0.9 0.2 110)', 'oklch(0.75 0.2 40)', 'oklch(0.75 0.18 280)', 'oklch(0.88 0.17 150)'];
const PAL_JUNGLE = ['oklch(0.5 0.12 150)', 'oklch(0.55 0.1 70)', 'oklch(0.45 0.08 190)', 'oklch(0.6 0.12 110)', 'oklch(0.5 0.1 40)', 'oklch(0.55 0.08 130)'];
const PAL_MARKER = ['oklch(0.92 0.16 100)', 'oklch(0.88 0.12 350)', 'oklch(0.9 0.13 150)', 'oklch(0.88 0.1 230)', 'oklch(0.9 0.13 60)', 'oklch(0.88 0.1 300)'];
const PAL_PAPERCUT = ['oklch(0.72 0.18 30)', 'oklch(0.78 0.16 80)', 'oklch(0.7 0.15 150)', 'oklch(0.68 0.14 250)', 'oklch(0.7 0.16 330)', 'oklch(0.75 0.14 190)'];

// O vermelho da seleção (o dono, 2026-12-02): a marca de seleção dentro do mapa é vermelha em todo estilo,
// e o `ui.sel` guardado no `visual` de um mapa não vale para ela (.delta-11/experiencia/sistema.md).
// Três tons do mesmo vermelho, cada um com 3:1 ou mais sobre o fundo em que entra:
// claro, nos fundos claros; escuro, nos escuros (Blueprint, Quadro negro, Neon, Retrô terminal, Slide escuro);
// meio, no meio-tom (o papel pardo do Mural de cartolina e do Recreio).
export const SELECAO = { claro: 'oklch(0.55 0.21 27)', escuro: 'oklch(0.72 0.18 25)', meio: 'oklch(0.45 0.19 27)' };
export function corDaSelecao(S) {
  const lb = lumOf(S && S.bg ? S.bg.color : null);
  if (lb == null) return SELECAO.claro;
  const ordem = lb < 0.18 ? [SELECAO.escuro, SELECAO.claro, SELECAO.meio] : [SELECAO.claro, SELECAO.meio, SELECAO.escuro];
  const lido = ordem.find((c) => contrast(lb, lumOf(c)) >= 3);
  if (lido) return lido;
  return ordem.reduce((a, c) => (contrast(lb, lumOf(c)) > contrast(lb, lumOf(a)) ? c : a));
}

const base = (o) => ({
  bg: { color: '#fafafa', pattern: 'dots', patternColor: '#dcdce0', ...o.bg },
  line: { mode: 'mono', color: '#a1a1aa', width: 1.5, taper: true, shape: 'curve', dash: false, glow: false, tip: 'none', ...o.line },
  box: { fill: 'solid', bgColor: '#ffffff', radius: 10, border: 1, borderColor: '#d4d4d8', borderStyle: 'solid', shadow: 'soft', fit: ['none', 'underline', 'highlight', 'watercolor'].includes((o.box || {}).fill), ...o.box },
  text: { font: 'geist', size: 14, weight: 400, caps: false, color: '#18181b', muted: '#71717a', font1: null, size1: null, weight1: null, ...o.text },
  root: { bg: '#18181b', fg: '#fafafa', radius: 22, font: null, size: 17, weight: 600, shape: 'box', ...o.root },
  types: { on: false, step: 'oklch(0.96 0.026 250)', stepBd: 'oklch(0.86 0.06 252)', stepFg: 'oklch(0.45 0.17 257)', example: 'oklch(0.975 0.055 95)', exampleBd: 'oklch(0.88 0.1 92)', proof: 'oklch(0.965 0.04 155)', proofBd: 'oklch(0.85 0.08 155)', substep: '#f4f4f5', ...o.types },
  ind: { stepNo: true, icons: true, aiDots: true, counts: true, ...o.ind },
  palette: o.palette || PAL_VIVID,
  ui: { sel: SELECAO.claro, dark: false, ...o.ui },
  family: o.family || 'clean', // clean | paint | chalk | terminal | comic | brutal | paper | neon | notebook | ink
  badge: { kind: 'block', ...o.badge }, // block | circle | hand | mono | stamp | pill | bracket
});

export const STYLES = {
  grafite: { label: 'Grafite', tribe: 'Sério e direto', ...base({ line: { shape: 'curve', width: 1.5, taper: true }, family: 'clean', badge: { kind: 'block' },}) },
  colorido: { label: 'Colorido', tribe: 'Uma cor por galho', ...base({ family: 'clean', badge: { kind: 'block' }, line: { mode: 'branch', shape: 'curve', width: 2.2, taper: true }, box: { border: 2, borderColor: 'branch', radius: 12 }, types: { on: true }, root: { shape: 'box' } }) },
  corporativo: { label: 'Corporativo', tribe: 'Empresa, MBA, gestão', ...base({ family: 'clean', badge: { kind: 'block' }, bg: { color: '#f5f6f8', pattern: 'none' }, line: { color: '#94a3b8', shape: 'round', width: 1.5, taper: false }, box: { radius: 3, border: 1, borderColor: '#cbd5e1', shadow: 'none' }, text: { font: 'inter', color: '#0f172a', muted: '#64748b' }, root: { bg: '#1e3a5f', fg: '#fff', radius: 4, weight: 700 }, types: { on: true, step: '#e8eef6', stepBd: '#b8c7dc', stepFg: '#1e3a5f', example: '#fff8e1', exampleBd: '#e7d9a8', proof: '#e8f5ec', proofBd: '#b4d8bf' } }) },
  editorial: { label: 'Editorial', tribe: 'Jornal, newsletter, thread', ...base({ family: 'ink', badge: { kind: 'circle' }, bg: { color: '#fdfcfa', pattern: 'none' }, line: { color: '#111', shape: 'straight', width: 1, taper: false, tip: 'dot' }, box: { fill: 'underline', radius: 0, border: 0, shadow: 'none' }, text: { font: 'serif', size: 15, color: '#111', muted: '#666' }, root: { bg: 'transparent', fg: '#111', radius: 0, font: 'playfair', size: 30, weight: 800, shape: 'none' }, types: { on: false }, palette: ['#c8102e', '#111', '#c8102e', '#111', '#c8102e', '#111'] }) },
  blueprint: { label: 'Blueprint', tribe: 'Engenharia e arquitetura', ...base({ family: 'terminal', badge: { kind: 'bracket' }, bg: { color: '#16407a', pattern: 'blueprint', patternColor: 'rgba(255,255,255,.14)' }, line: { color: 'rgba(255, 255, 255, .85)', shape: 'ortho', width: 1.2, taper: false, tip: 'dot' }, box: { fill: 'outline', bgColor: 'rgba(22,64,122,.6)', radius: 0, border: 1, borderColor: 'rgba(255,255,255,.9)', shadow: 'none' }, text: { font: 'jet', size: 13, color: '#fff', muted: 'rgba(255,255,255,.6)' }, root: { bg: '#fff', fg: '#16407a', radius: 0, font: 'jet', size: 16, weight: 700 }, ui: { sel: '#ffd166', dark: true } }) },
  tinta: { label: 'Livro', tribe: 'Leitura, resumo, fichamento', ...base({ family: 'ink', badge: { kind: 'circle' }, bg: { color: '#f6f1e7', pattern: 'paper', patternColor: 'rgba(90,70,40,.08)' }, line: { color: '#2b2622', shape: 's', width: 1, taper: false }, box: { fill: 'underline', radius: 0, border: 0, shadow: 'none' }, text: { font: 'serif', size: 15, color: '#2b2622', muted: '#7a6f63' }, root: { bg: 'transparent', fg: '#2b2622', radius: 0, font: 'serif', size: 26, weight: 600, shape: 'none' } }) },
  pena: { label: 'Papel e pena', tribe: 'Cartas, diário, história', ...base({ family: 'quill', badge: { kind: 'circle' }, bg: { color: '#e9dcc2', pattern: 'paper', patternColor: 'rgba(110,80,40,.16)' }, line: { color: '#3a2a1a', shape: 'quill', width: 2.4, taper: false, tip: 'none' }, box: { fill: 'none', radius: 0, border: 0, shadow: 'none' }, text: { font: 'quill', size: 16, weight: 400, color: '#3a2a1a', muted: 'rgba(58,42,26,.6)' }, root: { bg: 'transparent', fg: '#3a2a1a', radius: 0, font: 'quill', size: 24, weight: 400, shape: 'none' }, palette: ['#3a2a1a', '#7a1f1f', '#3a2a1a', '#7a1f1f', '#3a2a1a', '#7a1f1f'] }) },
  rabisco: { label: 'Rabisco', tribe: 'Bullet journal, brainstorm no papel', ...base({ family: 'doodle', badge: { kind: 'hand' }, bg: { color: '#fafcff', pattern: 'squared', patternColor: 'rgba(120,170,220,.32)' }, line: { mode: 'branch', shape: 'curve', width: 2.2, taper: false, tip: 'none' }, box: { fill: 'doodle', radius: 14, border: 2, borderColor: 'branch', shadow: 'none' }, text: { font: 'patrick', size: 18, weight: 400, color: '#1f1f1f', muted: '#6b6b6b' }, root: { bg: 'transparent', fg: '#1f1f1f', radius: 999, font: 'marker', size: 23, weight: 400, shape: 'circle' }, palette: ['#4fb3e0', '#f28c28', '#8e5bb5', '#2fa87a', '#a8c93a', '#e5407a', '#3d4fa0'], ui: { sel: '#e8552e' } }) },
  sketchnote: { label: 'Sketchnote', tribe: 'Anotações visuais, aula, palestra', ...base({ family: 'sketch', badge: { kind: 'caps' }, bg: { color: '#fbf6df', pattern: 'ruled', patternColor: 'rgba(120,110,90,.28)' }, line: { mode: 'fixed', color: '#2a2a2a', shape: 'fatarrow', width: 1.6, taper: false, tip: 'arrow' }, box: { fill: 'sketch', radius: 2, border: 1.6, borderColor: '#2a2a2a', shadow: 'none' }, text: { font: 'amatic', size: 24, weight: 400, color: '#2a2a2a', muted: '#6b665a', caps: true }, root: { bg: '#e0568c', fg: '#2a2a2a', radius: 999, font: 'amatic', size: 34, weight: 700, shape: 'oval' }, palette: ['#f6c343', '#9fd8dd', '#f4a48f', '#b8dfa6', '#c9b6e4', '#f7d49c'], ui: { sel: '#e0568c' } }) },
  caderno: { label: 'Caderno', tribe: 'Escola, vestibular, study', ...base({ family: 'notebook', badge: { kind: 'hand' }, bg: { color: '#fbfaf5', pattern: 'lines', patternColor: '#cfd8e6' }, line: { mode: 'branch', shape: 'hand', width: 2, taper: false }, box: { fill: 'highlight', radius: 4, border: 0, shadow: 'none' }, text: { font: 'caveat', size: 20, weight: 500, color: '#1f2a44' }, root: { bg: 'transparent', fg: '#1f2a44', radius: 0, font: 'caveat', size: 34, weight: 700, shape: 'none' }, palette: PAL_MARKER }) },
  lousa: { label: 'Quadro negro', tribe: 'Professores e explicadores', ...base({ family: 'chalk', badge: { kind: 'hand' }, bg: { color: '#2f4a3e', pattern: 'noise', patternColor: 'rgba(255,255,255,.06)' }, line: { color: 'rgba(255, 255, 255, .75)', shape: 'hand', width: 2, dash: true, taper: false }, box: { fill: 'none', radius: 0, border: 0, shadow: 'none' }, text: { font: 'caveat', size: 21, weight: 500, color: '#f4f1e6', muted: 'rgba(244,241,230,.6)' }, root: { bg: 'transparent', fg: '#fff', radius: 0, font: 'caveat', size: 36, weight: 700, shape: 'none' }, ui: { sel: '#ffd166', dark: true } }) },
  brutalista: { label: 'Brutalista', tribe: 'Designers e devs', ...base({ family: 'brutal', badge: { kind: 'block' }, bg: { color: '#ffffff', pattern: 'none' }, line: { color: '#000', shape: 'elbow', width: 3, taper: false }, box: { fill: 'solid', bgColor: '#fff', radius: 0, border: 3, borderColor: '#000', shadow: 'hard' }, text: { font: 'grotesk', size: 14, weight: 700, caps: true, color: '#000', muted: '#333' }, root: { bg: '#000', fg: '#fff', radius: 0, font: 'grotesk', size: 20, weight: 700 }, palette: ['#ff3b3b', '#ffd400', '#2d6bff', '#00c46a', '#ff7a00', '#b300ff'] }) },
  neon: { label: 'Neon', tribe: 'Gamers, tech, cyberpunk', ...base({ family: 'neon', badge: { kind: 'pill' }, bg: { color: '#0b0b14', pattern: 'grid', patternColor: 'rgba(120,80,255,.16)' }, line: { mode: 'branch', shape: 'round', width: 1.6, glow: true, taper: false }, box: { fill: 'outline', bgColor: 'rgba(11,11,20,.85)', radius: 6, border: 1.5, borderColor: 'branch', shadow: 'glow' }, text: { font: 'grotesk', size: 14, weight: 500, color: '#f2f2ff', muted: 'rgba(242,242,255,.55)' }, root: { bg: 'transparent', fg: '#fff', radius: 6, font: 'grotesk', size: 20, weight: 700, shape: 'box' }, palette: PAL_NEON, ui: { sel: '#ffffff', dark: true } }) },
  terminal: { label: 'Retrô terminal', tribe: 'Devs e sysadmins', ...base({ family: 'terminal', badge: { kind: 'bracket' }, bg: { color: '#050805', pattern: 'none' }, line: { color: '#33ff66', shape: 'ortho', width: 1, taper: false }, box: { fill: 'outline', bgColor: '#050805', radius: 0, border: 1, borderColor: '#33ff66', borderStyle: 'dashed', shadow: 'none' }, text: { font: 'jet', size: 13, color: '#33ff66', muted: 'rgba(51,255,102,.55)' }, root: { bg: '#33ff66', fg: '#050805', radius: 0, font: 'jet', size: 15, weight: 700 }, ui: { sel: '#ffff66', dark: true } }) },
  pastel: { label: 'Pastel suave', tribe: 'Planner, bullet journal', ...base({ family: 'clean', badge: { kind: 'pill' }, bg: { color: '#fbf8f6', pattern: 'none' }, line: { mode: 'branch', shape: 'curve', width: 2.5, taper: true }, box: { fill: 'solid', bgColor: 'branch', radius: 18, border: 0, shadow: 'soft' }, text: { font: 'nunito', size: 14, weight: 600, color: '#3d3a4a', muted: '#8a8697' }, root: { bg: '#3d3a4a', fg: '#fff', radius: 30, font: 'nunito', weight: 800 }, palette: PAL_PASTEL }) },
  aquarela: { label: 'Aquarela', tribe: 'Artistas e Pinterest', ...base({ family: 'paint', badge: { kind: 'hand' }, bg: { color: '#fbf7f0', pattern: 'paper', patternColor: 'rgba(120,90,60,.07)' }, line: { color: 'rgba(70, 60, 50, .55)', shape: 'hand', width: 1.4, taper: true }, box: { fill: 'watercolor', radius: 14, border: 0, shadow: 'none' }, text: { font: 'caveat', size: 19, weight: 500, color: '#3a3532', muted: '#8b837c', font1: 'lora', size1: 15, weight1: 500 }, root: { bg: 'transparent', fg: '#3a3532', radius: 0, font: 'lora', size: 28, weight: 600, shape: 'none' }, palette: ['oklch(0.85 0.1 300)', 'oklch(0.87 0.1 40)', 'oklch(0.86 0.09 160)', 'oklch(0.86 0.09 230)', 'oklch(0.9 0.1 90)', 'oklch(0.86 0.1 350)'] }) },
  recorte: { label: 'Mural de cartolina', tribe: 'Escola e material didático', ...base({ family: 'paper', badge: { kind: 'pen' }, line: { shape: 'marker', width: 2.6, taper: false, mode: 'branch', tip: 'none', shade: 0.28 }, bg: { color: '#c8a473', pattern: 'kraft', patternColor: 'rgba(90,60,30,.18)' }, box: { fill: 'solid', bgColor: 'branch', radius: 2, border: 0, shadow: 'paper', fit: false }, text: { font: 'nunito', size: 15, weight: 800, color: '#2b2521', muted: 'rgba(43,37,33,.7)', font1: 'grotesk', size1: 16, weight1: 700 }, root: { bg: '#f9c847', fg: '#2b2521', radius: 3, font: 'grotesk', size: 24, weight: 700, shape: 'box' }, palette: ['#4ab6d9', '#eb6092', '#abcc51', '#f39a4f', '#73cac4', '#f69dbb'] }) },
  manga: { label: 'Mangá / HQ', tribe: 'Anime e quadrinhos', ...base({ family: 'comic', badge: { kind: 'stamp' }, bg: { color: '#ffffff', pattern: 'halftone', patternColor: 'rgba(0,0,0,.18)' }, line: { color: '#000', shape: 'straight', width: 2.5, taper: false }, box: { fill: 'balloon', bgColor: '#fff', radius: 22, border: 2.5, borderColor: '#000', shadow: 'none' }, text: { font: 'bangers', size: 18, weight: 400, caps: true, color: '#000', muted: '#555' }, root: { bg: '#000', fg: '#fff', radius: 30, font: 'bangers', size: 28, weight: 400, shape: 'pill' } }) },
  selva: { label: 'Selva', tribe: 'Bem-estar, ecologia', ...base({ family: 'clean', badge: { kind: 'pill' }, bg: { color: '#eef0e6', pattern: 'none' }, line: { mode: 'branch', shape: 's', width: 3, taper: true }, box: { fill: 'solid', bgColor: '#ffffff', radius: 16, border: 1.5, borderColor: 'branch', shadow: 'none' }, text: { font: 'work', size: 14, color: '#22301f', muted: '#6b7a64' }, root: { bg: '#2f4a2b', fg: '#f0f4e8', radius: 40, font: 'work', weight: 600, shape: 'pill' }, palette: PAL_JUNGLE }) },
  slide: { label: 'Slide escuro', tribe: 'Palestras e projetor', ...base({ family: 'clean', badge: { kind: 'pill' }, bg: { color: '#1c1c21', pattern: 'none' }, line: { color: 'rgba(255, 255, 255, .4)', shape: 'round', width: 2, taper: false }, box: { fill: 'solid', bgColor: '#2a2a31', radius: 12, border: 0, shadow: 'none' }, text: { font: 'geist', size: 16, weight: 500, color: '#fafafa', muted: 'rgba(250,250,250,.55)' }, root: { bg: '#fafafa', fg: '#18181b', radius: 16, size: 22, weight: 700 }, ui: { sel: '#fff', dark: true } }) },
};
export const STYLE_ORDER = ['grafite', 'corporativo', 'editorial', 'blueprint', 'tinta', 'pena', 'rabisco', 'sketchnote', 'caderno', 'lousa', 'brutalista', 'neon', 'terminal', 'pastel', 'aquarela', 'recorte', 'manga', 'selva', 'slide', 'colorido'];

const merge = (a, b) => { const o = { ...a }; for (const k in b) { if (b[k] && typeof b[k] === 'object' && !Array.isArray(b[k])) o[k] = { ...(a[k] || {}), ...b[k] }; else if (b[k] !== undefined) o[k] = b[k]; } return o; };
// resolve estilo do mapa (string ou {base, ...overrides}); aceita também o antigo m.theme
export function resolveStyle(m) {
  let t = m && m.visual; if (!t && m && m.theme && typeof m.theme === 'string') t = { grafite: 'grafite', papel: 'tinta', oceano: 'blueprint', noite: 'slide' }[m.theme] || 'grafite';
  if (!t) return STYLES.grafite;
  if (typeof t === 'string') return STYLES[t === 'manuscrito' ? 'pena' : t] || STYLES.grafite;
  const b = STYLES[t.base === 'manuscrito' ? 'pena' : t.base] || STYLES.grafite; const { base: _b, ...rest } = t; return merge(b, rest);
}
export const fontCss = (id) => (FONTS[id] ? FONTS[id].css : id ? `'${id}', system-ui, sans-serif` : FONTS.geist.css);
export const branchColor = (S, i) => S.palette[((i % S.palette.length) + S.palette.length) % S.palette.length];

export function bgStyle(S) {
  const b = S.bg; const c = b.patternColor;
  switch (b.pattern) {
    case 'dots': return { backgroundColor: b.color, backgroundImage: `radial-gradient(${c} 1px, transparent 1px)`, size: 22 };
    case 'squared': return { backgroundColor: b.color, backgroundImage: `linear-gradient(${c} 1px, transparent 1px), linear-gradient(90deg, ${c} 1px, transparent 1px)`, size: 19 };
    case 'grid': return { backgroundColor: b.color, backgroundImage: `linear-gradient(${c} 1px, transparent 1px), linear-gradient(90deg, ${c} 1px, transparent 1px)`, size: 40 };
    case 'blueprint': return { backgroundColor: b.color, backgroundImage: `linear-gradient(${c} 1px, transparent 1px), linear-gradient(90deg, ${c} 1px, transparent 1px), linear-gradient(rgba(255,255,255,.05) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.05) 1px, transparent 1px)`, size: 100, sizes: '100px 100px, 100px 100px, 20px 20px, 20px 20px' };
    case 'ruled': return { backgroundColor: b.color, backgroundImage: `linear-gradient(${c} 1.2px, transparent 1.2px)`, size: 30 };
    case 'lines': return { backgroundColor: b.color, backgroundImage: `linear-gradient(${c} 1px, transparent 1px)`, size: 32 };
    case 'paper': return { backgroundColor: b.color, backgroundImage: `radial-gradient(${c} 0.6px, transparent 0.8px), radial-gradient(${c} 0.5px, transparent 0.7px)`, size: 7, sizes: '7px 7px, 11px 11px', fixed: true };
    case 'noise': return { backgroundColor: b.color, backgroundImage: `radial-gradient(${c} 0.7px, transparent 0.9px), radial-gradient(rgba(0,0,0,.12) 0.6px, transparent 0.8px)`, size: 5, sizes: '5px 5px, 9px 9px', fixed: true };
    case 'kraft': return { backgroundColor: b.color, backgroundImage: `radial-gradient(${c} 0.7px, transparent 0.9px), radial-gradient(rgba(255,240,210,.25) 0.6px, transparent 0.8px), repeating-linear-gradient(115deg, transparent 0 11px, rgba(255,255,255,.035) 11px 12px)`, size: 6, sizes: '6px 6px, 13px 13px, 40px 40px', fixed: true };
    case 'halftone': return { backgroundColor: b.color, backgroundImage: `radial-gradient(${c} 1.4px, transparent 1.6px)`, size: 8, fixed: true };
    default: return { backgroundColor: b.color, backgroundImage: 'none', size: 0 };
  }
}

// estilo da caixa de um nó
export function nodeBox(S, node, ctx) {
  const { depth, branch } = ctx; const t = node.type; const isRoot = t === 'root';
  const bc = branchColor(S, branch || 0);
  const lvl1 = !isRoot && depth === 1 && S.text.font1;
  const font = fontCss(isRoot ? S.root.font || S.text.font : lvl1 ? S.text.font1 : S.text.font);
  const pick = (v) => (v === 'branch' ? bc : v);
  const o = { fontFamily: font, textTransform: S.text.caps ? 'uppercase' : 'none', letterSpacing: S.text.caps ? '0.03em' : 'normal' };
  if (isRoot) {
    const sh = S.root.shape;
    Object.assign(o, { background: node.color || S.root.bg, color: S.root.fg, fontSize: S.root.size, lineHeight: 1.3, fontWeight: S.root.weight, padding: sh === 'none' ? '10px 6px' : '18px 24px', borderRadius: sh === 'pill' ? 999 : sh === 'circle' ? '50%' : S.root.radius, border: sh === 'none' ? 'none' : `1px solid ${node.color || S.root.bg}` });
    if (sh === 'oval') { o.borderRadius = '50% / 60%'; o.padding = '22px 44px'; o.minWidth = 230; o.maxWidth = 320; o.lineHeight = 1.05; o.sketchFill = S.root.bg; o.border = '2px solid #2a2a2a'; o.boxShadow = 'none'; o.minWidth = 170; o.textAlign = 'center'; o.letterSpacing = '0.04em'; o.handMeta = true; }
    if (sh === 'circle') { o.background = 'transparent'; o.border = 'none'; o.borderRadius = 999; o.padding = '34px 30px'; o.doodleRoot = S.ui.sel || '#e8552e'; o.boxShadow = 'none'; o.handMeta = true; o.minWidth = 150; o.lineHeight = 1.25; }
    if (sh === 'none' && node.color) { Object.assign(o, { background: node.color, border: 'none', borderRadius: 14, padding: '16px 26px', boxShadow: '0 8px 24px rgba(0,0,0,.14)', borderBottom: undefined }); o.color = readableText(node.color, S.root.fg, S.ui.dark); }
    else if (sh === 'none') { o.background = 'transparent'; o.border = 'none'; o.borderRadius = 0; o.padding = '8px 10px 12px';
      if (S.family === 'paint') { o.backgroundImage = `radial-gradient(ellipse 60% 100% at 50% 100%, color-mix(in oklch, ${S.palette[0]} 70%, white) 0%, color-mix(in oklch, ${S.palette[0]} 40%, white) 60%, transparent 100%)`; o.backgroundSize = '100% 14px'; o.backgroundRepeat = 'no-repeat'; o.backgroundPosition = 'bottom'; }
      else if (S.family === 'chalk' || S.family === 'notebook') { o.borderBottom = `3px solid ${S.root.fg}`; o.borderRadius = '0 0 255px 15px / 0 0 15px 225px'; }
      else if (S.family === 'quill') { o.borderBottom = `3px double ${S.root.fg}`; o.paddingBottom = 6; o.letterSpacing = '0.01em'; }
      else if (S.family === 'ballpoint') { o.borderBottom = 'none'; o.backgroundImage = wavySvg(S.root.fg, 3, 2); o.backgroundRepeat = 'repeat-x'; o.backgroundPosition = 'left bottom'; o.backgroundSize = '28px 6px'; o.paddingBottom = 14; }
      else o.borderBottom = `3px solid ${S.root.fg}`; }
    if (S.box.shadow === 'hard') o.boxShadow = `6px 6px 0 ${S.box.borderColor}`; else if (S.box.shadow === 'glow') o.boxShadow = `0 0 24px ${bc}`; else o.boxShadow = sh === 'none' || sh === 'circle' || sh === 'oval' ? 'none' : '0 8px 24px rgba(0,0,0,.18)';
    if (S.family === 'paper') { o.boxShadow = 'none'; o.filter = 'drop-shadow(3px 4px 0 rgba(60,40,20,.35))'; o.rotate = '-0.8deg'; o.borderRadius = 2; o.paperRoot = true; o.textTransform = 'uppercase'; o.letterSpacing = '0.04em'; o.lineHeight = 1.15; o.padding = '26px 26px 22px'; o.clipPath = 'polygon(0 2%, 2% 0, 30% 1%, 52% 0, 75% 1.2%, 98% 0, 100% 3%, 99% 40%, 100% 70%, 99.2% 97%, 97% 100%, 60% 99%, 40% 100%, 3% 99%, 0 96%, 0.8% 60%, 0 30%)'; o.tapeCorners = true; }
    return o;
  }
  const b = S.box; const fill = b.fill;
  const small = t === 'substep'; const fs = small ? Math.max(11, S.text.size - 1.5) : S.text.size;
  Object.assign(o, { color: S.text.color, fontSize: lvl1 && S.text.size1 ? S.text.size1 : fs, lineHeight: 1.45, fontWeight: lvl1 && S.text.weight1 ? S.text.weight1 : S.text.weight, padding: small ? '7px 11px' : '10px 14px', borderRadius: b.radius });
  let bg = pick(b.bgColor), bd = pick(b.borderColor), bw = b.border;
  if (S.types.on && !node.color) {
    if (t === 'step') { bg = S.types.step; bd = S.types.stepBd; }
    else if (t === 'example') { bg = S.types.example; bd = S.types.exampleBd; }
    else if (t === 'proof') { bg = S.types.proof; bd = S.types.proofBd; }
    else if (t === 'substep') { bg = S.types.substep; bd = 'transparent'; bw = Math.min(bw, 1); }
    else if (t === 'concept' || (t === 'note' && depth === 1)) { bd = bc; bw = Math.max(bw, 2); }
  }
  if (node.color) { bd = node.color; bg = fill === 'solid' && b.bgColor === 'branch' ? node.color : `color-mix(in oklch, ${node.color} 14%, ${fill === 'none' || fill === 'underline' ? 'transparent' : pick(b.bgColor)})`; bw = Math.max(bw, 1.5); }
  const special = (t === 'example' || t === 'proof') && !node.color;
  if (special && !S.types.on && typeof bg === 'string' && !/transparent|gradient/.test(bg)) bg = `color-mix(in oklch, ${S.text.color} 7%, ${bg})`;
  const bs = b.borderStyle === 'hand' ? 'solid' : b.borderStyle;
  switch (fill) {
    case 'none': Object.assign(o, { background: 'transparent', border: 'none', padding: small ? '5px 10px' : '6px 12px', lineHeight: 1.4 }); break;
    case 'underline': Object.assign(o, { background: 'transparent', border: 'none', borderBottom: `${Math.max(1, bw || 1)}px solid ${bd === 'transparent' ? S.text.color : node.color || (S.line.mode === 'branch' ? bc : S.text.color)}`, borderRadius: 0, padding: small ? '5px 10px 5px' : '6px 12px 6px', lineHeight: 1.4 }); break;
    case 'highlight': Object.assign(o, { background: `linear-gradient(transparent 22%, ${node.color ? `color-mix(in oklch, ${node.color} 40%, #fff)` : bc} 22%, ${node.color ? `color-mix(in oklch, ${node.color} 40%, #fff)` : bc} 88%, transparent 88%)`, border: 'none', borderRadius: 2, padding: small ? '2px 6px' : '3px 8px' }); break;
    case 'outline': Object.assign(o, { background: bg, border: `${bw}px ${bs} ${bd}` }); break;
    case 'sketch': { const c = node.color || bc; const lvl = ctx.depth === 1;
      if (lvl) Object.assign(o, { background: c, sketchFill: c, border: 'none', borderRadius: 3, padding: small ? '10px 20px' : '12px 24px', roughBox: '#2a2a2a', cornerBracket: 'both', lineHeight: 1.15, textAlign: 'center' });
      else Object.assign(o, { background: 'transparent', border: 'none', borderRadius: 0, padding: '4px 6px 4px 18px', lineHeight: 1.2, sketchMark: node.type === 'proof' ? 'star' : node.type === 'substep' ? 'dash' : 'dot', textAlign: 'left', highlight: node.type === 'example' ? null : (hashId(node.id) >>> 7) % 3 === 0 ? c : null });
      break; }
    case 'doodle': { const c = node.color || bc; const shp = node.type === 'example' ? 'oval' : node.type === 'proof' ? 'pill' : node.type === 'step' ? 'round' : (hashId(node.id) >>> 5) % 3 === 0 ? 'oval' : (hashId(node.id) >>> 5) % 3 === 1 ? 'pill' : 'round';
      Object.assign(o, { background: 'transparent', border: 'none', borderRadius: 14, padding: shp === 'oval' ? (small ? '10px 22px' : '12px 26px') : shp === 'pill' ? (small ? '7px 18px' : '9px 20px') : (small ? '8px 16px' : '10px 18px'), lineHeight: 1.35, doodle: c, doodleShape: shp, fontStyle: 'normal', textAlign: shp === 'oval' ? 'center' : undefined }); break; }
    case 'wavy': { const c = node.color || (S.line.mode === 'branch' ? bc : S.text.color); const hh = hashId(node.id); Object.assign(o, { background: 'transparent', border: 'none', borderRadius: 0, backgroundImage: wavySvg(c, 1.6, hh % 3), backgroundRepeat: 'repeat-x', backgroundPosition: `${-(hh % 11)}px 100%`, backgroundSize: '22px 5px', padding: small ? '5px 8px 8px' : '6px 10px 9px', lineHeight: 1.4 }); break; }
    case 'watercolor': { const hh = hashId(node.id); const r4 = [40 + (hh % 20), 45 + ((hh >> 3) % 20), 42 + ((hh >> 6) % 22), 46 + ((hh >> 9) % 18)]; const r5 = [55 - ((hh >> 2) % 18), 48 + ((hh >> 5) % 16), 52 - ((hh >> 8) % 14), 44 + ((hh >> 11) % 20)];
      Object.assign(o, { background: `radial-gradient(ellipse at ${30 + (hh % 30)}% ${35 + ((hh >> 4) % 30)}%, color-mix(in oklch, ${bc} 55%, white) 0%, ${bc} 62%, color-mix(in oklch, ${bc} 85%, #6b5a4a) 96%, transparent 100%)`, border: 'none', borderRadius: `${r4.join('% ')}% / ${r5.join('% ')}%`, padding: small ? '9px 16px' : '13px 22px', boxShadow: 'none' }); break; }
    case 'balloon': Object.assign(o, { background: bg, border: `${bw}px ${bs} ${bd}`, borderRadius: b.radius }); break;
    default: Object.assign(o, { background: bg, border: bw ? `${bw}px ${bs} ${bd}` : 'none' });
  }
  if (fill === 'solid' && b.bgColor === 'branch' && !node.color) { o.color = S.text.color; }
  // contraste automático: fundo escuro pede letra clara, fundo claro pede letra escura
  { const bgc = String(o.background || ''); const flat = /^(#[0-9a-f]{6}|oklch\([^)]*\))$/i.test(bgc) ? bgc : null;
    if (flat && (fill === 'solid' || fill === 'balloon' || fill === 'watercolor')) o.color = readableText(flat, o.color, S.ui.dark);
    else if (!flat && node.color && (fill === 'solid' || fill === 'balloon')) { /* color-mix 14%: fundo segue o do estilo */ o.color = readableText(S.bg.color, o.color, S.ui.dark); }
    else if (fill === 'outline' || fill === 'none' || fill === 'underline') { const under = flat && !/transparent/.test(bgc) ? flat : S.bg.color; o.color = readableText(under, o.color, S.ui.dark); }
  }
  if (fill !== 'watercolor') switch (b.shadow) {
    case 'hard': o.boxShadow = `4px 4px 0 ${bd === 'transparent' ? '#000' : bd}`; break;
    case 'glow': o.boxShadow = `0 0 14px ${bd}, inset 0 0 8px color-mix(in oklch, ${bd} 30%, transparent)`; break;
    case 'paper': o.boxShadow = 'none'; o.filter = 'drop-shadow(3px 4px 0 rgba(60,40,20,.28)) drop-shadow(0 8px 10px rgba(60,40,20,.18))'; break;
    case 'soft': o.boxShadow = fill === 'none' || fill === 'underline' || fill === 'highlight' ? 'none' : '0 1px 2px rgba(0,0,0,.06)'; break;
    default: o.boxShadow = 'none';
  }
  if (S.family === 'paper') {
    o.filter = 'drop-shadow(2px 3px 0 rgba(60,40,20,.35))';
    const hh = hashId(node.id); const rot = (((hh >>> 4) % 7) - 3) * 0.6; const j = (k) => 1 + ((hh >> k) & 3) * 0.9;
    o.tape = true;
    const pc = String(o.background || ''); const mm = pc.match(/^#([0-9a-f]{6})$/i);
    let lum = 1; if (mm) { const n = parseInt(mm[1], 16); const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }); lum = 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]; }
    const cWhite = 1.05 / (lum + 0.05), cDark = (lum + 0.05) / (0.0206 + 0.05); o.color = cWhite > cDark ? '#ffffff' : '#2b2521';
    o.borderRadius = 2; o.rotate = `${rot}deg`; o.padding = small ? '9px 13px' : '12px 16px';
    const kind = (hh >>> 7) % 4;
    if (kind === 0) o.clipPath = `polygon(${j(0) * 2}% 0, 100% ${j(2)}%, ${100 - j(4) * 2}% 100%, 0 ${100 - j(6)}%)`; // trapézio torto
    else if (kind === 1) o.clipPath = `polygon(0 ${8 + j(0)}%, ${6 + j(2)}% 0, 100% ${j(4)}%, 100% ${88 - j(6)}%, ${94 - j(8)}% 100%, 0 100%)`; // cantos cortados
    else if (kind === 2) o.clipPath = `polygon(0 0, ${92 - j(0)}% ${j(2)}%, 100% ${12 + j(4)}%, 100% 100%, ${j(6) * 2}% ${100 - j(8)}%, 0 ${100 - j(10) * 3}%)`; // etiqueta com ponta
    else o.clipPath = `polygon(0 ${j(0)}%, ${25 + j(2)}% 0, ${50 + j(4)}% ${j(6)}%, ${75 - j(8)}% 0, 100% ${j(10)}%, 100% ${100 - j(12)}%, ${75 + j(14)}% 100%, ${50 - j(16)}% ${100 - j(18)}%, ${25 - j(20)}% 100%, 0 ${100 - j(22)}%)`; // recorte ondulado
    o.backgroundImage = 'radial-gradient(rgba(0,0,0,.05) 0.6px, transparent 0.8px), repeating-linear-gradient(0deg, transparent 0 3px, rgba(255,255,255,.05) 3px 4px)'; o.backgroundSize = '5px 5px, 100% 4px';
    o.padding = small ? '12px 16px 10px' : '16px 20px 12px';
  }
  if (special) {
    const branchBoxed = S.box.bgColor === 'branch' || S.box.borderColor === 'branch' || S.box.fill === 'watercolor' || S.box.fill === 'highlight';
    const ink = node.color || (S.types.on ? (t === 'example' ? S.types.exampleBd : S.types.proofBd) : (S.line.mode === 'branch' || branchBoxed ? bc : S.text.color));
    const fam = S.family; const hh = hashId(node.id); const ex = t === 'example';
    const clear = () => { o.border = undefined; o.borderBottom = undefined; o.borderLeft = undefined; o.borderTop = undefined; o.borderRight = undefined; o.boxShadow = 'none'; };
    if (fam === 'paint') {
      // exemplo: respingo mais claro e aguado, sem contorno; prova: mancha densa com "borda de pigmento" e tinta mais escura
      clear(); const r4 = [50 + (hh % 20), 40 + ((hh >> 3) % 25), 55 - ((hh >> 6) % 20), 45 + ((hh >> 9) % 20)];
      o.borderRadius = `${r4.join('% ')}% / ${r4.slice().reverse().join('% ')}%`;
      if (ex) { o.background = `radial-gradient(ellipse at 40% 45%, color-mix(in oklch, ${ink} 25%, white) 0%, color-mix(in oklch, ${ink} 45%, white) 70%, transparent 100%)`; o.fontStyle = 'italic'; o.padding = small ? '10px 18px' : '14px 24px'; }
      else { o.background = ink; o.color = S.text.color; o.fontWeight = 600; o.fontVariant = 'small-caps'; o.letterSpacing = '0.03em'; o.padding = small ? '10px 18px' : '14px 24px'; o.boxShadow = `inset 0 0 0 3px color-mix(in oklch, ${ink} 55%, black), inset 0 0 14px 4px color-mix(in oklch, ${ink} 75%, black)`; }
    } else if (fam === 'chalk') {
      clear(); o.background = 'transparent';
      if (ex) { o.border = `1.5px dashed color-mix(in oklch, ${S.text.color} 60%, transparent)`; o.borderRadius = '255px 15px 225px 15px / 15px 225px 15px 255px'; o.fontStyle = 'italic'; o.padding = small ? '8px 14px' : '10px 16px'; }
      else { o.background = `color-mix(in oklch, ${S.text.color} 14%, transparent)`; o.borderRadius = 4; o.boxShadow = `inset 0 0 0 2px color-mix(in oklch, ${S.text.color} 70%, transparent)`; o.textDecoration = 'underline'; o.textDecorationStyle = 'wavy'; o.textUnderlineOffset = '4px'; o.padding = small ? '8px 14px' : '10px 16px'; }
    } else if (fam === 'terminal') {
      clear(); o.borderRadius = 0; o.background = S.box.bgColor === 'branch' ? 'transparent' : pick(S.box.bgColor);
      if (ex) { o.border = `1px dotted ${ink}`; o.color = `color-mix(in oklch, ${S.text.color} 75%, ${S.bg.color})`; o.fontStyle = 'italic'; }
      else { o.background = ink; o.color = S.bg.color; o.fontWeight = 700; o.border = `1px solid ${ink}`; }
    } else if (fam === 'comic') {
      clear(); o.border = `${S.box.border || 2.5}px solid ${S.box.borderColor === 'branch' ? bc : S.box.borderColor}`;
      if (ex) { o.borderRadius = '50% / 60%'; o.background = '#fff'; o.fontStyle = 'italic'; o.padding = small ? '10px 22px' : '14px 28px'; o.borderStyle = 'dashed'; }
      else { o.borderRadius = 0; o.background = '#ffe94a'; o.color = '#000'; o.borderRadius = '2px 14px 2px 14px'; o.boxShadow = '4px 4px 0 #000'; o.fontWeight = 700; }
    } else if (fam === 'brutal') {
      clear(); o.border = `3px solid #000`; o.borderRadius = 0;
      if (ex) { o.background = 'repeating-linear-gradient(45deg, #fff 0 6px, #f0f0f0 6px 12px)'; o.fontStyle = 'italic'; o.boxShadow = 'none'; }
      else { o.background = '#000'; o.color = '#fff'; o.boxShadow = `6px 6px 0 ${S.palette[0]}`; }
    } else if (fam === 'paper') {
      clear(); const hh2 = hashId(node.id); o.backgroundImage = 'none';
      if (ex) { o.background = '#fff9b1'; o.color = '#3b2f1e'; o.borderRadius = 1; o.clipPath = 'none'; o.rotate = `${(((hh2 >>> 3) % 9) - 4) * 0.8}deg`; o.fontStyle = 'italic'; o.fontWeight = 600; o.padding = small ? '14px 16px 14px' : '18px 18px 18px'; o.borderTop = '14px solid rgba(0,0,0,.06)'; o.filter = 'drop-shadow(2px 4px 3px rgba(60,40,20,.3))'; o.tape = false; }
      else { o.background = '#fbf8f1'; o.color = '#2b2521'; o.borderRadius = 1; o.clipPath = 'none'; o.rotate = `${(((hh2 >>> 5) % 5) - 2) * 0.7}deg`; o.border = 'none'; o.backgroundImage = 'repeating-linear-gradient(0deg, transparent 0 21px, rgba(60,90,160,.18) 21px 22px)'; o.backgroundSize = '100% 22px'; o.fontWeight = 700; o.padding = small ? '14px 18px 12px' : '16px 22px 14px 20px'; o.filter = 'drop-shadow(2px 3px 0 rgba(60,40,20,.35))'; o.stamp = true; o.tape = true; }
    } else if (fam === 'neon') {
      clear(); o.borderRadius = S.box.radius;
      if (ex) { o.border = `1px dashed ${ink}`; o.background = 'transparent'; o.color = `color-mix(in oklch, ${ink} 70%, white)`; o.fontStyle = 'italic'; o.boxShadow = 'none'; }
      else { o.border = `2px solid ${ink}`; o.background = `color-mix(in oklch, ${ink} 18%, transparent)`; o.boxShadow = `0 0 18px ${ink}, inset 0 0 12px color-mix(in oklch, ${ink} 40%, transparent)`; o.fontWeight = 700; o.textShadow = `0 0 8px ${ink}`; }
    } else if (fam === 'notebook') {
      clear(); o.background = 'transparent';
      if (ex) { o.background = `linear-gradient(transparent 22%, color-mix(in oklch, ${ink} 60%, #fff) 22%, color-mix(in oklch, ${ink} 60%, #fff) 88%, transparent 88%)`; o.borderRadius = 2; o.fontStyle = 'italic'; o.padding = small ? '2px 8px' : '3px 10px'; }
      else { o.border = `2px solid ${S.text.color}`; o.borderRadius = '255px 15px 225px 15px / 15px 225px 15px 255px'; o.background = 'rgba(255,255,255,.6)'; o.fontWeight = 700; o.padding = small ? '6px 12px' : '8px 14px'; }
    } else if (fam === 'sketch') {
      if (ex) { o.background = '#f4a48f'; o.sketchFill = '#f4a48f'; o.border = '2px solid #2a2a2a'; o.borderRadius = '50% / 55%'; o.padding = small ? '10px 26px' : '12px 30px'; o.minWidth = 180; o.speechTail = true; o.lineHeight = 1.1; o.sketchMark = null; o.highlight = null; o.fontStyle = 'normal'; o.textAlign = 'center'; }
      else { o.fontWeight = 700; }
    } else if (fam === 'doodle') {
      if (ex) { o.doodle = '#b7c934'; o.fontStyle = 'italic'; o.doodleIcon = 'bulb'; }
      else { o.doodleStrong = true; o.doodleIcon = 'check'; }
    } else if (fam === 'quill') {
      clear(); o.background = 'transparent'; o.borderRadius = 0;
      if (ex) { o.borderLeft = `1px solid ${S.text.color}`; o.color = `color-mix(in oklch, ${S.text.color} 85%, ${S.bg.color})`; o.padding = small ? '2px 8px 2px 12px' : '3px 10px 3px 14px'; o.fontSize = (o.fontSize || 15) * 0.95; }
      else { o.background = 'transparent'; o.padding = small ? '4px 30px 4px 8px' : '6px 34px 6px 10px'; o.waxSeal = S.palette[1] || '#7a1f1f'; }
    } else if (fam === 'ballpoint') {
      clear(); o.background = 'transparent'; o.borderRadius = 0; o.backgroundImage = 'none';
      if (ex) { o.borderLeft = `2px solid ${ink}`; o.borderTop = `2px solid ${ink}`; o.borderBottom = `2px solid ${ink}`; o.borderRadius = '6px 0 0 6px / 12px 0 0 12px'; o.borderRight = 'none'; o.padding = small ? '4px 8px 4px 10px' : '5px 10px 5px 12px'; o.fontStyle = 'italic'; }
      else { o.border = `1.8px solid ${ink}`; o.borderRadius = '255px 25px 225px 25px / 25px 225px 25px 255px'; o.rotate = '-0.6deg'; o.padding = small ? '6px 12px' : '8px 14px'; }
    } else if (fam === 'ink') {
      clear(); o.background = 'transparent'; o.borderRadius = 0;
      if (ex) { o.borderLeft = `2px solid color-mix(in oklch, ${S.text.color} 45%, transparent)`; o.fontStyle = 'italic'; o.color = `color-mix(in oklch, ${S.text.color} 80%, ${S.bg.color})`; o.padding = small ? '4px 10px 4px 12px' : '6px 12px 6px 14px'; }
      else { o.borderTop = `1px solid ${S.text.color}`; o.borderBottom = `3px double ${S.text.color}`; o.fontVariant = 'small-caps'; o.letterSpacing = '0.02em'; o.padding = small ? '6px 10px' : '8px 12px'; }
    } else {
      // clean: nota com canto dobrado e tracejado; prova: bloco com faixa lateral
      const r = typeof o.borderRadius === 'number' ? o.borderRadius : 10;
      if (ex) { o.borderRadius = `2px ${Math.max(r, 12)}px ${Math.max(r, 12)}px ${Math.max(r, 12)}px`; o.background = fill === 'none' || fill === 'underline' ? `color-mix(in oklch, ${ink} 10%, transparent)` : `color-mix(in oklch, ${ink} 12%, ${S.bg.color})`; o.border = `1.5px dashed ${ink}`; o.borderBottom = undefined; o.fontStyle = 'italic'; o.boxShadow = 'none'; o.padding = small ? '8px 12px' : '10px 14px'; }
      else { o.borderRadius = 3; o.borderLeft = `5px solid ${ink}`; o.borderTop = o.borderRight = o.borderBottom = `1px solid color-mix(in oklch, ${ink} 40%, transparent)`; o.border = undefined; o.background = fill === 'none' || fill === 'underline' ? `color-mix(in oklch, ${ink} 7%, transparent)` : `color-mix(in oklch, ${ink} 6%, ${S.bg.color})`; o.fontWeight = Math.max(500, +o.fontWeight || 400); o.boxShadow = 'none'; o.padding = small ? '8px 12px' : '10px 14px'; }
    }
  }
  for (const k in o) if (o[k] === undefined) delete o[k];
  return o;
}
function hashId(s) { let h = 0; for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0; return h; }

// paleta de amostras coerente com o estilo ativo (usada nos seletores de cor do nó)
function okl(c){ const m=/oklch\(([\d.]+) ([\d.]+) ([\d.]+)\)/.exec(c); if(m) return {l:+m[1],c:+m[2],h:+m[3]}; const x=/^#([0-9a-f]{6})$/i.exec(c||''); if(!x) return null; const n=parseInt(x[1],16); let r=(n>>16&255)/255,g=(n>>8&255)/255,b=(n&255)/255; const lin=(v)=>v<=0.04045?v/12.92:Math.pow((v+0.055)/1.055,2.4); r=lin(r);g=lin(g);b=lin(b); const l_=Math.cbrt(0.4122214708*r+0.5363325363*g+0.0514459929*b),m_=Math.cbrt(0.2119034982*r+0.6806995451*g+0.1073969566*b),s_=Math.cbrt(0.0883024619*r+0.2817188376*g+0.6299787005*b); const L=0.2104542553*l_+0.7936177850*m_-0.0040720468*s_,A=1.9779984951*l_-2.4285922050*m_+0.4505937099*s_,B=0.0259040371*l_+0.7827717662*m_-0.8086757660*s_; let h=Math.atan2(B,A)*180/Math.PI; if(h<0)h+=360; return {l:L,c:Math.hypot(A,B),h}; }
const oks=(o)=>`oklch(${o.l.toFixed(3)} ${o.c.toFixed(3)} ${o.h.toFixed(1)})`;
function lumOf(c) { const o = okl(c); if (!o) return null; // aproximação: L de oklch -> luminância relativa
  const Y = Math.pow(o.l, 3); return Math.max(0, Math.min(1, Y)); }
function contrast(l1, l2) { const [a, b] = l1 > l2 ? [l1, l2] : [l2, l1]; return (a + 0.05) / (b + 0.05); }
// devolve a cor de texto legível sobre bg; se `wanted` já lê bem, mantém
export function readableText(bg, wanted, dark) {
  const lb = lumOf(bg); if (lb == null) return wanted;
  if (wanted) { const lw = lumOf(wanted); if (lw != null && contrast(lb, lw) >= 3) return wanted; }
  return contrast(lb, 1) >= contrast(lb, 0.02) ? '#ffffff' : '#1a1a1e';
}
function wavySvg(color, w, seed) { const a = 1.6 + (seed % 3) * 0.3; const d = `M0 3 Q 5.5 ${3 - a} 11 3 T 22 3`; const s = `<svg xmlns='http://www.w3.org/2000/svg' width='22' height='6' viewBox='0 0 22 6'><path d='${d}' fill='none' stroke='${color}' stroke-width='${w}' stroke-linecap='round'/></svg>`; return `url("data:image/svg+xml,${encodeURIComponent(s)}")`; }
export function stylePalette(S) {
  const pal = (S.palette || PAL_VIVID).slice(0, 6).map(okl).filter(Boolean);
  const dark = !!S.ui.dark; const fam = S.family;
  // segunda linha: variação no mesmo "clima" do estilo
  const shift = (o) => {
    if (fam === 'neon') return { l: Math.min(0.95, o.l + 0.06), c: Math.max(0.12, o.c * 0.7), h: (o.h + 20) % 360 };
    if (fam === 'paint' || fam === 'notebook') return { l: Math.min(0.94, o.l + 0.05), c: o.c * 0.7, h: (o.h + 25) % 360 };
    if (o.l > 0.75) return { l: o.l - 0.06, c: Math.min(0.13, o.c * 1.3), h: (o.h + 18) % 360 }; // pastéis: um tom mais cheio
    return { l: Math.min(0.9, o.l + 0.18), c: o.c * 0.75, h: (o.h + 15) % 360 }; // vivas: um tom mais claro
  };
  const box = pal.map(oks).concat(pal.map((o) => oks(shift(o))));
  const bgL = (okl(S.bg.color) || { l: dark ? 0.2 : 0.97 }).l;
  const neutrals = dark ? ['#ffffff', '#d4d4d8', '#a1a1aa', '#52525b'] : ['#18181b', '#52525b', '#a1a1aa', '#ffffff'];
  const ink = pal.map((o) => oks({ l: dark ? Math.max(o.l, 0.78) : Math.min(o.l, 0.5), c: Math.max(o.c, 0.1), h: o.h }));
  const line = pal.map((o) => oks({ l: dark ? Math.max(o.l, 0.7) : bgL > 0.9 && o.l > 0.75 ? o.l - 0.12 : o.l, c: o.c, h: o.h }));
  return { box, text: neutrals.concat(ink), line: neutrals.slice(0, 3).concat(line) };
}

// cor da linha para um galho
function darken(hex, amt) { const m = /^#([0-9a-f]{6})$/i.exec(hex || ''); if (!m) return hex; const n = parseInt(m[1], 16); const f = 1 - amt; const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => Math.round(c * f)); return '#' + ch.map((c) => c.toString(16).padStart(2, '0')).join(''); }
export function edgeStroke(S, branch, depth, nodeColor) {
  if (S.line.mode === 'node' && nodeColor) return nodeColor;
  if (S.line.mode === 'branch') { const c = branchColor(S, branch); return S.line.shade ? darken(c, S.line.shade) : c; }
  return S.line.color;
}
export function edgeWidth(S, depth) { const w = S.line.width; return S.line.taper ? Math.max(1, w - (depth - 1) * 0.5) : w; }

// re-desenha o caminho conforme a forma (a partir do M x1 y1 C … x2 y2 padrão do layout)
export function reshape(d, shape, seed) {
  const m = d.match(/M ([-\d.]+) ([-\d.]+) C ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)/);
  if (!m || shape === 'curve') return d;
  let [x1, y1, cx1, cy1, cx2, cy2, x2, y2] = m.slice(1).map(Number);
  // orientação vem do layout: tronco horizontal (cx1 == cx2) ou vertical (cy1 == cy2); só sem tronco usa dx/dy
  const hasHX = Math.abs(cx1 - cx2) < 0.5 && Math.abs(cx1 - x1) > 0.5, hasVY = Math.abs(cy1 - cy2) < 0.5 && Math.abs(cy1 - y1) > 0.5;
  const horiz0 = hasHX ? true : hasVY ? false : Math.abs(x2 - x1) > Math.abs(y2 - y1);
  const MX = hasHX ? cx1 : (x1 + x2) / 2;
  const MY = hasVY ? cy1 : (y1 + y2) / 2;
  if (shape === 'marker') {
    // rabisco leve: vai até o destino, volta parte do caminho e vai de novo, cada passada com tremida própria
    const h = hashId(seed || d); const len0 = Math.hypot(x2 - x1, y2 - y1) || 1; const ux = (x2 - x1) / len0, uy = (y2 - y1) / len0; const nx = -uy, ny = ux; const o = 14;
    const sx = x1 - ux * o, sy = y1 - uy * o, ex = x2 + ux * o, ey = y2 + uy * o; const dx = ex - sx, dy = ey - sy;
    const j = (k, s) => ((((h >>> k) & 7) - 3.5) * s);
    const seg = (ax, ay, bx, by, k, amp) => { const ddx = bx - ax, ddy = by - ay; const w1 = j(k, amp) + amp, w2 = j(k + 3, amp) - amp; return `C ${ax + ddx * 0.3 + nx * w1} ${ay + ddy * 0.3 + ny * w1} ${ax + ddx * 0.7 + nx * w2} ${ay + ddy * 0.7 + ny * w2} ${bx} ${by}`; };
    const passes = 2; const back = 0.28 + ((h >>> 13) & 3) * 0.05;
    let p = `M ${sx} ${sy} ` + seg(sx, sy, ex, ey, 0, 1.2);
    for (let i = 1; i < passes; i++) { const bx = ex - dx * back + nx * j(15 + i * 4, 1.2), by = ey - dy * back + ny * j(15 + i * 4, 1.2); p += ' ' + seg(ex, ey, bx, by, 6 + i * 5, 2.2) + ' ' + seg(bx, by, ex + nx * j(20 + i, 0.8), ey + ny * j(20 + i, 0.8), 9 + i * 5, 1.8); }
    return p;
  }
  // encaixe: se quase alinhado, desenha reto
  const SNAP = 8;
  if (Math.abs(y2 - y1) <= SNAP && Math.abs(x2 - x1) > 20) return `M ${x1} ${y1} L ${x2} ${y2}`;
  if (Math.abs(x2 - x1) <= SNAP && Math.abs(y2 - y1) > 20) return `M ${x1} ${y1} L ${x2} ${y2}`;
  if (shape === 'straight') return `M ${x1} ${y1} L ${x2} ${y2}`;
  if (shape === 'ortho') { return horiz0 ? `M ${x1} ${y1} L ${MX} ${y1} L ${MX} ${y2} L ${x2} ${y2}` : `M ${x1} ${y1} L ${x1} ${MY} L ${x2} ${MY} L ${x2} ${y2}`; }
  if (shape === 'quill') {
    // pena: traço único com pressão variável, firme no início e afinando no fim; devolve fita fechada (preenchimento)
    const h = hashId(seed || d); const j = (k) => (((h >> k) & 7) - 3.5) * 1.3; const N = 14; const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    const c1x = x1 + (x2 - x1) * 0.35 + j(0), c1y = y1 + j(2) - 4, c2x = x1 + (x2 - x1) * 0.65 + j(4), c2y = y2 + j(6) + 3;
    const B = (t) => { const u = 1 - t; return [u*u*u*x1 + 3*u*u*t*c1x + 3*u*t*t*c2x + t*t*t*x2, u*u*u*y1 + 3*u*u*t*c1y + 3*u*t*t*c2y + t*t*t*y2]; };
    const L = [], Rr = []; const w0 = 1.9;
    for (let i = 0; i <= N; i++) { const t = i / N; const [px, py] = B(t); const [qx, qy] = B(Math.min(1, t + 0.01)); const dx = qx - px, dy = qy - py; const ln = Math.hypot(dx, dy) || 1; const nx = -dy / ln, ny = dx / ln; const w = (w0 * (0.35 + 0.65 * Math.pow(1 - t, 1.4)) + 0.25) / 2 * (1 + 0.12 * Math.sin(t * 9 + (h % 7))); L.push(`${px + nx * w} ${py + ny * w}`); Rr.push(`${px - nx * w} ${py - ny * w}`); }
    return `M ${L.join(' L ')} L ${Rr.reverse().join(' L ')} Z`;
  }
  if (shape === 'petal') {
    // seta gorda que É a ligação: fita verde do nó pai até o filho, seguindo a curva do galho, cabeça barbada no filho
    const hh = hashId(seed || d); const jj = (k, s = 1) => ((((hh >>> k) & 7) - 3.5) * s);
    const dist = Math.hypot(x2 - x1, y2 - y1) || 1; const ux = (x2 - x1) / dist, uy = (y2 - y1) / dist;
    const gap = 8, headLen = 24, headHalf = 19;
    // ponta segue a tangente FINAL da curva (não a reta nó→nó), senão a cabeça entorta
    const sy = uy * 16, sx = -Math.abs(uy) * 6; // separa as bases ao longo da borda do nó
    const P0 = [x1 + sx, y1 + sy], P1 = [cx1 + sx * 0.5, cy1 + sy * 0.6], P2 = [cx2, cy2], P3 = [x2, y2];
    const cub = (t) => { const u = 1 - t; return [u*u*u*P0[0] + 3*u*u*t*P1[0] + 3*u*t*t*P2[0] + t*t*t*P3[0], u*u*u*P0[1] + 3*u*u*t*P1[1] + 3*u*t*t*P2[1] + t*t*t*P3[1]]; };
    const cubD = (t) => { const u = 1 - t; const dx = 3*u*u*(P1[0]-P0[0]) + 6*u*t*(P2[0]-P1[0]) + 3*t*t*(P3[0]-P2[0]); const dy = 3*u*u*(P1[1]-P0[1]) + 6*u*t*(P2[1]-P1[1]) + 3*t*t*(P3[1]-P2[1]); const l = Math.hypot(dx,dy)||1; return [dx/l, dy/l]; };
    const [edx, edy] = cubD(1); const tip = [x2 - edx * gap, y2 - edy * gap];
    // t do pescoço: recua headLen+gap a partir do fim
    const neckDist = gap + headLen; const tNeck = Math.max(0.05, 1 - neckDist / dist);
    const Nc = cub(tNeck); const [tanx, tany] = cubD(tNeck); const pnx = -tany, pny = tanx;
    const M = 12; const w = 14; const Lp = [], Rp = []; const tStart = Math.min(0.3, 30 / dist);
    for (let i = 0; i <= M; i++) { const t = tStart + (i / M) * (tNeck - tStart); const c = cub(t); const [tx, ty] = cubD(t); const px = -ty, py = tx; const taper = 1 - 0.5 * (i / M); Lp.push([c[0] + px * w * taper, c[1] + py * w * taper]); Rp.push([c[0] - px * w * taper, c[1] - py * w * taper]); }
    const barbL = [Nc[0] + pnx * headHalf, Nc[1] + pny * headHalf];
    const barbR = [Nc[0] - pnx * headHalf, Nc[1] - pny * headHalf];
    const outline = [...Lp, barbL, tip, barbR, ...Rp.reverse()];
    const rp = (P2a, r) => { const n = P2a.length; let s = ''; for (let i = 0; i < n; i++) { const p0 = P2a[(i - 1 + n) % n], p1 = P2a[i], p2 = P2a[(i + 1) % n]; const v1x = p0[0] - p1[0], v1y = p0[1] - p1[1], v2x = p2[0] - p1[0], v2y = p2[1] - p1[1]; const l1 = Math.hypot(v1x, v1y) || 1, l2 = Math.hypot(v2x, v2y) || 1; const rr = Math.min(r, l1 / 2, l2 / 2); const ax = (p1[0] + v1x / l1 * rr).toFixed(1), ay = (p1[1] + v1y / l1 * rr).toFixed(1); const bx2 = (p1[0] + v2x / l2 * rr).toFixed(1), by2 = (p1[1] + v2y / l2 * rr).toFixed(1); s += (i === 0 ? `M ${ax} ${ay} ` : `L ${ax} ${ay} `) + `Q ${p1[0].toFixed(1)} ${p1[1].toFixed(1)} ${bx2} ${by2} `; } return s + 'Z'; };
    return rp(outline, 5);
  }
  if (shape === 'fatarrow') {
    // seta gorda: fita afinando (base larga → pescoço fino) e cabeça, com TODOS os cantos arredondados
    const N = 12; const pts = []; const c1x = +m[3], c1y = +m[4], c2x = +m[5], c2y = +m[6];
    for (let i = 0; i <= N; i++) { const t = i / N, u = 1 - t; pts.push([u*u*u*x1 + 3*u*u*t*c1x + 3*u*t*t*c2x + t*t*t*x2, u*u*u*y1 + 3*u*u*t*c1y + 3*u*t*t*c2y + t*t*t*y2]); }
    const headLen = 22; const L = pts.length; const ex = pts[L-1][0], ey = pts[L-1][1]; const px = pts[L-2][0], py = pts[L-2][1]; let dx = ex - px, dy = ey - py; const dl = Math.hypot(dx, dy) || 1; dx /= dl; dy /= dl;
    const bx = ex - dx * headLen, by = ey - dy * headLen; const nx = -dy, ny = dx;
    const body = pts.slice(0, L - 1); body.push([bx, by]);
    const Lf = [], Rr = []; for (let i = 0; i < body.length; i++) { const x = body[i][0], y = body[i][1]; const nxt = body[Math.min(i + 1, body.length - 1)], prv = body[Math.max(i - 1, 0)]; let tx = nxt[0] - prv[0], ty = nxt[1] - prv[1]; const tl = Math.hypot(tx, ty) || 1; tx /= tl; ty /= tl; const f = i / (body.length - 1 || 1); const w = 4 + 6 * (1 - f) * (1 - f); Lf.push([x - ty * w, y + tx * w]); Rr.push([x + ty * w, y - tx * w]); }
    const outline = [...Lf, [bx + nx * 9, by + ny * 9], [ex, ey], [bx - nx * 9, by - ny * 9], ...Rr.reverse()];
    const rp = (P, r) => { const n = P.length; let s = ''; for (let i = 0; i < n; i++) { const p0 = P[(i - 1 + n) % n], p1 = P[i], p2 = P[(i + 1) % n]; const v1x = p0[0] - p1[0], v1y = p0[1] - p1[1], v2x = p2[0] - p1[0], v2y = p2[1] - p1[1]; const l1 = Math.hypot(v1x, v1y) || 1, l2 = Math.hypot(v2x, v2y) || 1; const rr = Math.min(r, l1 / 2, l2 / 2); const ax = p1[0] + v1x / l1 * rr, ay = p1[1] + v1y / l1 * rr; const bx2 = p1[0] + v2x / l2 * rr, by2 = p1[1] + v2y / l2 * rr; s += (i === 0 ? `M ${ax} ${ay} ` : `L ${ax} ${ay} `) + `Q ${p1[0]} ${p1[1]} ${bx2} ${by2} `; } return s + 'Z'; };
    return rp(outline, 8);
  }
  if (shape === 'ballpoint') {
    // esferográfica: espessura constante, pequenos desvios de mão, curva rápida
    const h = hashId(seed || d); const j = (k) => (((h >> k) & 7) - 3.5) * 0.9; const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    return `M ${x1} ${y1} C ${x1 + (x2 - x1) * 0.4 + j(0)} ${y1 + j(2)} ${mx + j(4)} ${my + j(6)} ${mx} ${my} S ${x1 + (x2 - x1) * 0.75 + j(8)} ${y2 + j(10)} ${x2} ${y2}`;
  }
  if (shape === 'hand') { const h = hashId(seed || d); const j = (k) => (((h >> k) & 7) - 3.5) * 1.6; const mx = (x1 + x2) / 2, my = (y1 + y2) / 2; return `M ${x1} ${y1} Q ${mx + j(0)} ${my + j(3) - 6} ${mx} ${my} T ${x2} ${y2}`; }
  const horiz = horiz0;
  if (shape === 'round') { const r = Math.min(18, Math.abs(MX - x1), Math.abs(x2 - MX), Math.abs(MY - y1), Math.abs(y2 - MY), Math.abs(y2 - y1) / 2, Math.abs(x2 - x1) / 2); if (r < 3) return horiz ? `M ${x1} ${y1} L ${MX} ${y1} L ${MX} ${y2} L ${x2} ${y2}` : `M ${x1} ${y1} L ${x1} ${MY} L ${x2} ${MY} L ${x2} ${y2}`; const sx = Math.sign(x2 - x1) || 1, sy = Math.sign(y2 - y1) || 1; if (horiz) { const mx = MX; if (Math.abs(y2 - y1) < 1) return `M ${x1} ${y1} L ${x2} ${y2}`; return `M ${x1} ${y1} L ${mx - r * sx} ${y1} Q ${mx} ${y1} ${mx} ${y1 + r * sy} L ${mx} ${y2 - r * sy} Q ${mx} ${y2} ${mx + r * sx} ${y2} L ${x2} ${y2}`; } const my = MY; if (Math.abs(x2 - x1) < 1) return `M ${x1} ${y1} L ${x2} ${y2}`; return `M ${x1} ${y1} L ${x1} ${my - r * sy} Q ${x1} ${my} ${x1 + r * sx} ${my} L ${x2 - r * sx} ${my} Q ${x2} ${my} ${x2} ${my + r * sy} L ${x2} ${y2}`; }
  if (shape === 'elbow') { return horiz ? `M ${x1} ${y1} L ${MX} ${y1} L ${x2} ${y2}` : `M ${x1} ${y1} L ${x1} ${MY} L ${x2} ${y2}`; }
  if (shape === 'taper') { return d; }
  if (shape === 'arc') { const dx = x2 - x1, dy = y2 - y1; const dist = Math.hypot(dx, dy); const r = dist * 1.1; return `M ${x1} ${y1} A ${r} ${r} 0 0 ${horiz ? (dy >= 0 ? 1 : 0) : (dx >= 0 ? 0 : 1)} ${x2} ${y2}`; }
  if (shape === 's') { const mx = (x1 + x2) / 2, my = (y1 + y2) / 2; return horiz ? `M ${x1} ${y1} C ${x1 + (x2 - x1) * 0.9} ${y1} ${x1 + (x2 - x1) * 0.1} ${y2} ${x2} ${y2}` : `M ${x1} ${y1} C ${x1} ${y1 + (y2 - y1) * 0.9} ${x2} ${y1 + (y2 - y1) * 0.1} ${x2} ${y2}`; }
  return d;
}

export const LINE_SHAPES = [
  { id: 'marker', label: 'Canetinha', d: 'M2 22 C 14 24 22 4 38 6' },
  { id: 'fatarrow', label: 'Seta gorda', d: 'M2 22 C 14 22 20 8 32 6 M28 3 L 36 5 L 30 11' },
  { id: 'curve', label: 'Curva', d: 'M2 22 C 20 22 20 6 38 6' },
  { id: 's', label: 'Curva forte', d: 'M2 22 C 34 22 6 6 38 6' },
  { id: 'straight', label: 'Reta', d: 'M2 22 L 38 6' },
  { id: 'elbow', label: 'Diagonal', d: 'M2 22 L 28 22 L 38 6' },
  { id: 'ortho', label: 'Ortogonal', d: 'M2 22 L 20 22 L 20 6 L 38 6' },
  { id: 'round', label: 'Cantos redondos', d: 'M2 22 L 14 22 Q 20 22 20 16 L 20 12 Q 20 6 26 6 L 38 6' },
  { id: 'arc', label: 'Arco', d: 'M2 22 A 30 30 0 0 1 38 6' },
  { id: 'hand', label: 'À mão', d: 'M2 22 Q 12 26 20 15 T 38 6' },
  { id: 'quill', label: 'Pena', d: 'M2 22 C 14 22 22 8 38 6' },
];
// miniatura SVG de um estilo (para a galeria)
export function thumb(S) {
  const bg = bgStyle(S); const bc = (i) => branchColor(S, i);
  const lc = (i) => (S.line.mode === 'branch' ? bc(i) : S.line.color);
  const box = (x, y, w, i) => {
    const b = S.box; const fill = b.fill; const col = b.bgColor === 'branch' ? bc(i) : b.bgColor; const bd = b.borderColor === 'branch' ? bc(i) : b.borderColor;
    if (fill === 'none') return `<rect x="${x}" y="${y}" width="${w}" height="10" fill="none"/>`;
    if (fill === 'underline') return `<line x1="${x}" y1="${y + 10}" x2="${x + w}" y2="${y + 10}" stroke="${S.line.mode === 'branch' ? bc(i) : S.text.color}" stroke-width="1.2"/>`;
    if (fill === 'highlight') return `<rect x="${x}" y="${y + 2}" width="${w}" height="7" fill="${bc(i)}"/>`;
    if (fill === 'watercolor') return `<ellipse cx="${x + w / 2}" cy="${y + 5}" rx="${w / 2 + 2}" ry="7" fill="${bc(i)}" opacity=".8"/>`;
    const r = typeof b.radius === 'number' ? Math.min(5, b.radius / 3) : 3;
    const sh = b.shadow === 'hard' ? `<rect x="${x + 1.5}" y="${y + 1.5}" width="${w}" height="10" fill="${bd}"/>` : '';
    return `${sh}<rect x="${x}" y="${y}" width="${w}" height="10" rx="${r}" fill="${fill === 'outline' ? S.bg.color : col}" stroke="${b.border ? bd : 'none'}" stroke-width="${Math.min(2, b.border)}"/>`;
  };
  const rootShape = S.root.shape === 'oval' ? `<ellipse cx="40" cy="30" rx="16" ry="10" fill="${S.root.bg}" stroke="#2a2a2a" stroke-width="1.5"/>` : S.root.shape === 'circle' ? `<circle cx="40" cy="30" r="12" fill="none" stroke="${S.ui.sel}" stroke-width="2"/>` : S.root.shape === 'none' ? `<line x1="24" y1="34" x2="56" y2="34" stroke="${S.root.fg}" stroke-width="2"/>` : `<rect x="22" y="22" width="36" height="14" rx="${S.root.shape === 'pill' ? 7 : Math.min(6, S.root.radius / 3)}" fill="${S.root.bg === 'transparent' ? S.text.color : S.root.bg}"/>`;
  const shape = S.line.shape; const line = (i, y) => { const x1 = 58, y1 = 29, x2 = 78, y2 = y + 5; const mx = (x1 + x2) / 2; const d = shape === 'straight' || shape === 'hand' || shape === 'quill' || shape === 'ballpoint' ? `M${x1} ${y1} L${x2} ${y2}` : shape === 'ortho' ? `M${x1} ${y1} H${mx} V${y2} H${x2}` : `M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2} ${y2}`; return `<path d="${d}" fill="none" stroke="${lc(i)}" stroke-width="${Math.min(2.5, S.line.width)}" ${S.line.dash ? 'stroke-dasharray="3 2"' : ''}/>`; };
  const pat = bg.backgroundImage !== 'none' ? `<rect width="120" height="60" fill="${S.bg.patternColor}" opacity=".35" mask="url(#m)"/>` : '';
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60" width="120" height="60"><rect width="120" height="60" fill="${S.bg.color}"/>${pat}${line(0, 8)}${line(1, 25)}${line(2, 42)}${rootShape}${box(78, 8, 34, 0)}${box(78, 25, 34, 1)}${box(78, 42, 34, 2)}<rect x="82" y="12" width="20" height="2" fill="${S.box.fill === 'highlight' || S.box.fill === 'none' ? S.text.color : S.box.bgColor === 'branch' && S.box.fill === 'solid' ? S.text.color : S.text.color}" opacity=".7"/><rect x="82" y="29" width="16" height="2" fill="${S.text.color}" opacity=".7"/><rect x="82" y="46" width="22" height="2" fill="${S.text.color}" opacity=".7"/></svg>`;
}
export const thumbUrl = (S) => 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(thumb(S)).replace(/'/g, '%27').replace(/\(/g, '%28').replace(/\)/g, '%29');

export const TRIBES = ['Todos', 'Estudo', 'Tech', 'Trabalho', 'Design', 'Arte', 'Planner', 'Bem-estar'];
export const COMMUNITY = [
  { id: 'c1', name: 'Café & caderno', tribe: 'Estudo', visual: { base: 'caderno', bg: { color: '#f7f0e3', pattern: 'grid', patternColor: '#e3d6bf' } } },
  { id: 'c2', name: 'Vaporwave', tribe: 'Tech', visual: { base: 'neon', bg: { color: '#1a0b2e', pattern: 'grid', patternColor: 'rgba(255,113,206,.2)' }, palette: ['#ff71ce', '#01cdfe', '#05ffa1', '#b967ff', '#fffb96', '#ff71ce'] } },
  { id: 'c3', name: 'Suíço', tribe: 'Design', visual: { base: 'brutalista', box: { shadow: 'none', border: 2 }, line: { width: 2 }, text: { font: 'inter', caps: false, weight: 600 }, root: { bg: '#e30613', font: 'inter' } } },
  { id: 'c4', name: 'Diário de campo', tribe: 'Estudo', visual: { base: 'tinta', text: { font: 'lora' }, line: { shape: 'hand' } } },
  { id: 'c5', name: 'Reunião sóbria', tribe: 'Trabalho', visual: { base: 'corporativo', line: { shape: 'curve' }, root: { bg: '#111827' }, types: { on: false } } },
  { id: 'c6', name: 'Floresta', tribe: 'Bem-estar', visual: { base: 'selva', bg: { color: '#e6ebdc', pattern: 'paper', patternColor: 'rgba(60,80,40,.1)' } } },
  { id: 'c7', name: 'Matrix', tribe: 'Tech', visual: { base: 'terminal', line: { glow: true } } },
  { id: 'c8', name: 'Algodão doce', tribe: 'Planner', visual: { base: 'pastel', palette: ['oklch(0.86 0.08 350)', 'oklch(0.88 0.07 230)', 'oklch(0.9 0.07 300)', 'oklch(0.9 0.08 180)', 'oklch(0.92 0.08 90)', 'oklch(0.88 0.08 20)'] } },
  { id: 'c9', name: 'Revista', tribe: 'Trabalho', visual: { base: 'editorial', text: { font: 'inter', size: 14 } } },
  { id: 'c10', name: 'Shōnen', tribe: 'Arte', visual: { base: 'manga', bg: { pattern: 'halftone', patternColor: 'rgba(0,0,0,.25)' } } },
  { id: 'c11', name: 'Planta baixa', tribe: 'Design', visual: { base: 'blueprint', line: { shape: 'ortho', tip: 'arrow' } } },
  { id: 'c12', name: 'Giz colorido', tribe: 'Estudo', visual: { base: 'lousa', line: { mode: 'branch', dash: false }, palette: ['#ffd6a5', '#caffbf', '#9bf6ff', '#ffc6ff', '#fdffb6', '#bdb2ff'] } },
  { id: 'c13', name: 'Aquarela de domingo', tribe: 'Arte', visual: { base: 'aquarela', text: { font: 'caveat', size: 19 } } },
  { id: 'c14', name: 'Semana zen', tribe: 'Planner', visual: { base: 'pastel', bg: { color: '#f4efe9', pattern: 'dots', patternColor: '#e2d8cc' }, text: { font: 'lora', weight: 400 } } },
  { id: 'c15', name: 'Recreio', tribe: 'Estudo', visual: { base: 'recorte', line: { width: 5 } } },
];
