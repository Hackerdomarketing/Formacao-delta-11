// Funções puras: importar/exportar, templates, IA simulada, renderização em PNG.
const STOP = new Set('para como com sem mais menos uma umas uns dos das que por pelo pela nos nas num numa isso esse essa este esta aos seu sua seus suas quando onde qual quais sobre entre depois antes ainda muito pouco cada todo toda todos todas fazer'.split(' '));

export const TEMPLATES = [
  { id: 'projeto', name: 'Plano de projeto', desc: 'Objetivo, entregas, prazos e riscos', md: `# Nome do projeto
- Objetivo
  - Definir o resultado esperado
  - Definir como medir o sucesso
- Entregas
  - Listar as entregas principais
  - Ordenar por prioridade
- Prazos
  - Marcar a data final
  - Dividir em marcos
- Riscos
  - Listar o que pode dar errado
  - Definir um plano B para cada risco` },
  { id: 'estudo', name: 'Estudo de um tema', desc: 'Conceitos, exemplos e revisão', md: `# Tema de estudo
- Conceitos principais
  - Ler o capítulo de introdução
  - Anotar as definições
- Exemplos
  - Resolver três exercícios
- Dúvidas
- Revisão
  - Revisar no dia seguinte
  - Revisar depois de uma semana` },
  { id: 'reuniao', name: 'Reunião', desc: 'Pauta, decisões e próximos passos', md: `# Reunião
- Pauta
- Decisões
- Próximos passos
  - Definir responsáveis
  - Definir prazos
- Pendências` },
  { id: 'swot', name: 'Análise SWOT', desc: 'Forças, fraquezas, oportunidades, ameaças', md: `# Análise SWOT
- Forças
- Fraquezas
- Oportunidades
- Ameaças` },
  { id: 'brainstorm', name: 'Brainstorm', desc: 'Ideias soltas para agrupar depois', md: `# Pergunta do brainstorm
- Ideia 1
- Ideia 2
- Ideia 3
- Ideia 4` },
  { id: 'lancamento', name: 'Lançamento de produto', desc: 'Público, oferta, divulgação e métricas', md: `# Lançamento
- Público
  - Descrever quem compra
- Oferta
  - Definir preço
  - Definir bônus
- Divulgação
  - Escolher os canais
  - Montar o calendário
- Métricas
  - Definir a meta de vendas` },
];

const typeFor = (depth, text) => {
  if (depth === 0) return 'root';
  if (/^(ex(emplo)?\s*[:.-])/i.test(text)) return 'example';
  if (/^(prova|dado|fonte)\s*[:.-]/i.test(text)) return 'proof';
  return depth === 1 ? 'concept' : depth === 2 ? 'step' : 'substep';
};
const clean = (t) => { const r = t.replace(/^(ex(emplo)?|prova|dado|fonte)\s*[:.-]\s*/i, '').trim(); return r ? r[0].toUpperCase() + r.slice(1) : r; };

// Texto indentado / Markdown -> [{depth, text, note}]
export function parseOutline(src) {
  const rows = [];
  for (const raw of String(src || '').replace(/\r/g, '').split('\n')) {
    if (!raw.trim()) continue;
    const quote = raw.trim().match(/^>\s?(.*)$/);
    if (quote && rows.length) { const r = rows[rows.length - 1]; r.note = (r.note ? r.note + '\n' : '') + quote[1]; continue; }
    const h = raw.match(/^\s*(#{1,6})\s+(.*)$/);
    if (h) { rows.push({ lvl: h[1].length - 1, heading: true, text: h[2].trim() }); continue; }
    const ind = raw.match(/^[\t ]*/)[0].replace(/\t/g, '  ').length;
    const text = raw.trim().replace(/^([-*+•]|\d+[.)])\s+/, '').replace(/^\[( |x)\]\s*/i, '');
    rows.push({ lvl: null, ind, text });
  }
  if (!rows.length) return [];
  const headMax = rows.filter((r) => r.heading).reduce((a, r) => Math.max(a, r.lvl), -1);
  const inds = [...new Set(rows.filter((r) => !r.heading).map((r) => r.ind))].sort((a, b) => a - b);
  rows.forEach((r) => { if (!r.heading) r.lvl = headMax + 1 + inds.indexOf(r.ind); });
  const min = Math.min(...rows.map((r) => r.lvl));
  rows.forEach((r) => (r.lvl -= min));
  const tops = rows.filter((r) => r.lvl === 0).length;
  if (tops > 1 || rows[0].lvl !== 0) { rows.forEach((r) => (r.lvl += 1)); rows.unshift({ lvl: 0, text: 'Mapa importado' }); }
  let prev = 0;
  return rows.map((r, i) => { const d = i === 0 ? 0 : Math.max(1, Math.min(r.lvl, prev + 1)); prev = d; return { depth: d, text: r.text, note: r.note || '' }; });
}

// [{depth,text,note}] -> nodes
export function rowsToNodes(rows, uid, by, method) {
  const nodes = {}; const stack = []; let rootId = null; const at = Date.now();
  rows.forEach((r) => {
    const id = uid('n'); const parent = r.depth === 0 ? null : stack[r.depth - 1];
    const order = parent ? Object.values(nodes).filter((n) => n.parentId === parent).length + 1 : 0;
    let type = typeFor(r.depth, r.text); if (method === 'livre' && (type === 'concept' || type === 'step' || type === 'substep')) type = 'note';
    const text = type === 'example' || type === 'proof' ? clean(r.text) : r.text;
    nodes[id] = { id, parentId: parent || null, text, type, order, confirmed: true, ai: null, note: r.note || '', by, at };
    if (r.depth === 0) rootId = id;
    stack[r.depth] = id; stack.length = r.depth + 1;
  });
  return { nodes, rootId };
}

const kidsOf = (nodes, id) => Object.values(nodes).filter((n) => n.parentId === id).sort((a, b) => a.order - b.order);

export function toMarkdown(m, opts = {}) {
  const notes = opts.notes !== false; const rootId = opts.branchId || m.rootId;
  const out = [];
  const walk = (id, d) => {
    const n = m.nodes[id];
    const label = (n.emoji ? n.emoji + ' ' : '') + (n.type === 'example' ? 'Exemplo: ' : n.type === 'proof' ? 'Prova: ' : '') + (n.text || '');
    if (d === 0) out.push('# ' + label); else if (d === 1) out.push('', '## ' + label); else out.push('  '.repeat(d - 2) + '- ' + label);
    const pad = d <= 1 ? '' : '  '.repeat(d - 1);
    if (notes && n.note) n.note.split('\n').forEach((l) => out.push(pad + '> ' + l));
    (n.links || []).forEach((l) => out.push(pad + (d <= 1 ? '' : '  ') + `[${l.title}](${l.url})`));
    kidsOf(m.nodes, id).forEach((k) => walk(k.id, d + 1));
  };
  walk(rootId, 0);
  return out.join('\n') + '\n';
}
export function toText(m, opts = {}) {
  const rootId = opts.branchId || m.rootId;
  const out = [];
  const walk = (id, d) => { const n = m.nodes[id]; out.push('\t'.repeat(d) + (n.text || '')); kidsOf(m.nodes, id).forEach((k) => walk(k.id, d + 1)); };
  walk(rootId, 0);
  return out.join('\n') + '\n';
}
export function download(name, data, mime) {
  const blob = data instanceof Blob ? data : new Blob([data], { type: mime });
  const url = URL.createObjectURL(blob); const a = document.createElement('a');
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
export const slug = (s) => (s || 'mapa').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'mapa';

const FILL = { note: '#ffffff', root: '#18181b', concept: '#ffffff', step: 'oklch(0.96 0.026 250)', substep: '#f4f4f5', example: 'oklch(0.975 0.055 95)', proof: 'oklch(0.965 0.04 155)' };
const STROKE = { note: '#d4d4d8', root: '#18181b', step: 'oklch(0.86 0.06 252)', substep: '#e4e4e7', example: 'oklch(0.88 0.1 92)', proof: 'oklch(0.85 0.08 155)' };
// As letras que o desenho vai usar: as do estilo e das ideias (e a do título, no post e no vídeo), só as que vêm de fora.
export function letrasDoDesenho(m, lay, S, SS, post) {
  const doProduto = new Set(Object.values(SS.FONTS).map((f) => f.css.split(',')[0]));
  const letras = new Map();
  const juntar = (css, peso, italico, texto) => {
    const primeira = String(css).split(',')[0].trim();
    if (!doProduto.has(primeira)) return;
    const familia = primeira.replace(/["']/g, '');
    const chave = `${italico ? 'italic ' : ''}${peso} 16px "${familia}"`;
    const l = letras.get(chave) || { familia, fonte: chave, sinais: new Set('Aa') };
    for (const c of texto + texto.toUpperCase()) l.sinais.add(c);
    letras.set(chave, l);
  };
  for (const id in lay.pos) {
    const p = lay.pos[id]; const n = (lay.nodes || m.nodes)[id]; if (!n || id === '__ghost') continue;
    const box = SS.nodeBox(S, n, { depth: p.depth, branch: p.branch }); const st = n.style || {};
    juntar(st.font ? SS.fontCss(st.font) : box.fontFamily, st.bold ? 700 : st.weight || box.fontWeight || 400, st.italic, String(n.text || ''));
  }
  if (post) juntar(SS.fontCss(S.root.font || S.text.font), 700, false, m.title || '');
  return [...letras.values()].map((l) => ({ familia: l.familia, fonte: l.fonte, texto: [...l.sinais].join('') }));
}
// A folha (`<link>` do index.html) que pede a família: 'pronta', 'falhou' ou 'esperando'.
function folhaDe(doc, familia) {
  const pedido = `family=${familia.replace(/ /g, '+')}`;
  const folhas = [...doc.querySelectorAll('link[href^="https://fonts.googleapis.com/css2"]')]
    .filter((l) => l.getAttribute('href').split('&').join('?').split('?').some((p) => p === pedido || p.startsWith(pedido + ':')));
  if (!folhas.length || folhas.some((l) => l.sheet && l.media !== 'print' && !l.dataset.falhou)) return 'pronta';
  return folhas.every((l) => l.dataset.falhou) ? 'falhou' : 'esperando';
}
// Espera a folha e depois a letra, tudo dentro do prazo. `false`: a letra faltou (a lista do `load` veio vazia, ou não veio a tempo).
export async function esperarLetras(letras, { doc = document, prazo = 4000 } = {}) {
  if (!doc.fonts?.load) return true;
  let acabou = false; let relogio;
  const fim = new Promise((r) => { relogio = setTimeout(() => r(false), prazo); });
  const uma = async ({ familia, fonte, texto }) => {
    while (!acabou) {
      const folha = folhaDe(doc, familia);
      if (folha === 'falhou') return false;
      if (folha === 'pronta') {
        try { return (await doc.fonts.load(fonte, texto)).length > 0; } catch { return false; }
      }
      await new Promise((r) => setTimeout(r, 50));
    }
    return false;
  };
  try {
    return await Promise.race([Promise.all(letras.map(uma)).then((r) => r.every(Boolean)), fim]);
  } finally { acabou = true; clearTimeout(relogio); }
}
// Desenha o mapa respeitando o estilo visual. post: null | '1x1' | '9x16' | '16x9'
export function renderCanvas(m, lay, S, SS, post) {
  const b = lay.bounds, pad = 56, sc = 2;
  const mapW = b.w + pad * 2, mapH = b.h + pad * 2;
  const draw = (c) => {
    c.translate(pad - b.x, pad - b.y); c.lineCap = 'round'; c.lineJoin = 'round';
    const labels = [];
    lay.edges.forEach((e) => {
      const p = lay.pos[e.id], n = lay.nodes && lay.nodes[e.id]; if (!p || e.id === '__ghost') return;
      const ns = (n && n.style) || {};
      const col = ns.lineColor || SS.edgeStroke(S, p.branch, p.depth, n && n.color);
      const lw = ns.lineWidth || SS.edgeWidth(S, p.depth);
      c.save(); if (S.line.glow) { c.shadowColor = col; c.shadowBlur = 10; }
      c.strokeStyle = col; c.lineWidth = lw; if (S.line.dash || ns.lineDash) c.setLineDash([lw * 4, lw * 3]);
      c.stroke(new Path2D(SS.reshape(e.d, S.line.shape, e.id))); c.restore();
      if (ns.lineLabel) labels.push([bezMid(e.d), ns.lineLabel]);
    });
    (m.conns || []).forEach((k) => { const d = connPath(lay, k); if (!d) return; c.save(); const col = k.color || S.text.muted; const lw = k.width || 1.5; c.strokeStyle = col; c.lineWidth = lw; if (k.dash) c.setLineDash([lw * 4, lw * 3]); else c.setLineDash([6, 5]); c.stroke(new Path2D(d)); c.restore(); if (k.label) labels.push([bezMid(d), k.label]); });
    for (const id in lay.pos) {
      const p = lay.pos[id], n = (lay.nodes || m.nodes)[id]; if (!n || id === '__ghost') continue;
      const box = SS.nodeBox(S, n, { depth: p.depth, branch: p.branch }); const st = n.style || {};
      const r = typeof box.borderRadius === 'number' ? Math.min(box.borderRadius, p.h / 2) : 12;
      const solid = (v) => v && typeof v === 'string' && !/gradient|transparent|^none/.test(v) ? v : null;
      const bgc = solid(box.background); const bm = String(box.border || '').match(/([\d.]+)px \w+ (.+)$/);
      const ubm = String(box.borderBottom || '').match(/([\d.]+)px \w+ (.+)$/);
      c.save();
      if (/gradient/.test(String(box.background))) { const mm = String(box.background).match(/(oklch\([^)]+\)|#[0-9a-f]{3,8}|rgba?\([^)]+\))/i); if (mm) { c.globalAlpha = 0.8; c.fillStyle = mm[1]; c.beginPath(); c.roundRect(p.x, p.y + p.h * 0.18, p.w, p.h * 0.66, 4); c.fill(); c.globalAlpha = 1; } }
      if (bgc) { if (S.box.shadow === 'hard' && n.type !== 'root') { c.fillStyle = bm ? bm[2] : '#000'; c.beginPath(); c.roundRect(p.x + 4, p.y + 4, p.w, p.h, r); c.fill(); } if (S.box.shadow === 'glow' && bm) { c.shadowColor = bm[2]; c.shadowBlur = 14; } c.fillStyle = bgc; c.beginPath(); c.roundRect(p.x, p.y, p.w, p.h, r); c.fill(); c.shadowBlur = 0; }
      if (bm && parseFloat(bm[1]) > 0) { c.strokeStyle = bm[2]; c.lineWidth = parseFloat(bm[1]); if (/dashed/.test(box.border)) c.setLineDash([5, 4]); c.beginPath(); c.roundRect(p.x, p.y, p.w, p.h, r); c.stroke(); c.setLineDash([]); }
      if (ubm) { c.strokeStyle = ubm[2]; c.lineWidth = parseFloat(ubm[1]); c.beginPath(); c.moveTo(p.x, p.y + p.h); c.lineTo(p.x + p.w, p.y + p.h); c.stroke(); }
      const fs = parseFloat(st.size || box.fontSize) || 14; const fam = st.font ? SS.fontCss(st.font) : box.fontFamily;
      c.font = `${st.italic ? 'italic ' : ''}${st.bold ? 700 : st.weight || box.fontWeight || 400} ${fs}px ${fam}`; c.fillStyle = st.textColor || box.color || '#18181b'; c.textBaseline = 'top';
      let text = (n.emoji ? n.emoji + ' ' : '') + String(n.text || '').replace(/\*\*|__|\*/g, '').replace(/\n/g, ' ');
      let badgeW = 0;
      if (n.type === 'step' && S.ind.stepNo) { const lbl = ('PASSO ' + p.stepNo); c.save(); c.font = `600 10.5px 'Geist Mono', monospace`; badgeW = c.measureText(lbl).width + 12; c.restore(); n.__badge = lbl; }
      if (S.text.caps && n.type !== 'root') text = text.toUpperCase();
      const root = n.type === 'root'; const px = root ? 22 : 14, maxW = p.w - px * 2, lh = fs * 1.4;
      const words = text.split(/\s+/); const lines = []; let line = '';
      words.forEach((w) => { const t = line ? line + ' ' + w : w; if (c.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t; });
      if (line) lines.push(line);
      const top = p.y + (p.h - lines.length * lh) / 2;
      if (badgeW) { const bx = p.x + px, by = top + (lh - 18) / 2; c.save(); c.fillStyle = S.types.on ? S.types.stepFg : (st.textColor || box.color || S.text.color); c.beginPath(); c.roundRect(bx, by, badgeW, 18, 4); c.fill(); c.fillStyle = S.bg.color; c.font = `600 10.5px 'Geist Mono', monospace`; c.textBaseline = 'middle'; c.fillText(n.__badge, bx + 6, by + 9.5); c.restore(); delete n.__badge; }
      lines.forEach((l, i) => { const lw = c.measureText(l).width; c.fillText(l, root ? p.x + (p.w - lw) / 2 : p.x + px + (i === 0 ? badgeW + (badgeW ? 8 : 0) : 0), top + i * lh); });
      c.restore();
    }
    labels.forEach(([mid, text]) => { if (!mid) return; c.save(); c.font = "500 12px 'Geist', system-ui, sans-serif"; c.textAlign = 'center'; c.textBaseline = 'middle'; const w = c.measureText(text).width; c.fillStyle = S.bg.color; c.fillRect(mid.x - w / 2 - 5, mid.y - 9, w + 10, 18); c.fillStyle = S.text.color; c.fillText(text, mid.x, mid.y); c.restore(); });
  };
  const fill = (c, W, H) => { c.fillStyle = S.bg.color; c.fillRect(0, 0, W, H); const pat = S.bg.patternColor; c.fillStyle = pat; const step = S.bg.pattern === 'grid' || S.bg.pattern === 'blueprint' ? 40 : S.bg.pattern === 'lines' ? 32 : 22;
    if (S.bg.pattern === 'dots' || S.bg.pattern === 'halftone') for (let x = 0; x < W; x += step) for (let y = 0; y < H; y += step) { c.beginPath(); c.arc(x, y, 1, 0, 7); c.fill(); }
    if (S.bg.pattern === 'grid' || S.bg.pattern === 'blueprint' || S.bg.pattern === 'lines') { c.strokeStyle = pat; c.lineWidth = 1; for (let y = 0; y < H; y += step) { c.beginPath(); c.moveTo(0, y); c.lineTo(W, y); c.stroke(); } if (S.bg.pattern !== 'lines') for (let x = 0; x < W; x += step) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, H); c.stroke(); } } };
  if (!post) {
    const cv = document.createElement('canvas'); cv.width = mapW * sc; cv.height = mapH * sc; const c = cv.getContext('2d'); c.scale(sc, sc); fill(c, mapW, mapH); draw(c); return cv;
  }
  const [W, H] = post === '9x16' ? [1080, 1920] : post === '16x9' ? [1920, 1080] : [1080, 1080];
  const cv = document.createElement('canvas'); cv.width = W; cv.height = H; const c = cv.getContext('2d'); fill(c, W, H);
  const head = post === '16x9' ? 150 : 200, foot = 110, side = 70;
  c.fillStyle = S.text.color; c.textBaseline = 'top'; c.font = `700 ${post === '9x16' ? 64 : 56}px ${SS.fontCss(S.root.font || S.text.font)}`;
  const title = m.title || ''; const tw = c.measureText(title).width; c.fillText(title.length > 60 ? title.slice(0, 58) + '…' : title, Math.max(side, (W - tw) / 2), post === '16x9' ? 56 : 80);
  const avW = W - side * 2, avH = H - head - foot; const k = Math.min(avW / mapW, avH / mapH, 2.2);
  c.save(); c.translate((W - mapW * k) / 2, head + (avH - mapH * k) / 2); c.scale(k, k); draw(c); c.restore();
  c.font = `500 26px 'Geist', system-ui, sans-serif`; c.fillStyle = S.text.muted; const sig = (m.author ? m.author + '  ·  ' : '') + 'feito no Ramifica'; const sw = c.measureText(sig).width; c.fillText(sig, (W - sw) / 2, H - foot + 36);
  return cv;
}
const tint = (hex) => hex + '1f';
const bezMid = (d) => {
  const m = d && d.match(/^M ([-\d.]+) ([-\d.]+) C ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)/);
  if (!m) { const m2 = d && d.match(/^M ([-\d.]+) ([-\d.]+)[\s\S]* ([-\d.]+) ([-\d.]+)$/); return m2 ? { x: (+m2[1] + +m2[3]) / 2, y: (+m2[2] + +m2[4]) / 2 } : null; }
  const [, x1, y1, c1x, c1y, c2x, c2y, x2, y2] = m.map(Number);
  return { x: 0.125 * x1 + 0.375 * c1x + 0.375 * c2x + 0.125 * x2, y: 0.125 * y1 + 0.375 * c1y + 0.375 * c2y + 0.125 * y2 };
};
export function printImage(dataUrl, title, opts = {}) {
  const landscape = opts.w && opts.h ? opts.w >= opts.h : true;
  const foot = [title, opts.author].filter(Boolean).join(' · ').replace(/</g, '');
  const f = document.createElement('iframe');
  f.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0';
  document.body.appendChild(f);
  const d = f.contentDocument;
  d.open(); d.write(`<!doctype html><title>${title.replace(/</g, '')}</title><style>@page{size:${landscape ? 'landscape' : 'portrait'};margin:14mm}body{margin:0;font-family:system-ui;min-height:92vh;display:flex;flex-direction:column;align-items:center;justify-content:center}img{max-width:100%;max-height:82vh;display:block}footer{font-size:11px;color:#777;margin-top:14px;text-align:center}</style><img src="${dataUrl}"><footer>${foot}</footer>`); d.close();
  const img = d.querySelector('img');
  const go = () => { try { f.contentWindow.focus(); f.contentWindow.print(); } catch (e) {} setTimeout(() => f.remove(), 60000); };
  if (img.complete) setTimeout(go, 100); else img.onload = () => setTimeout(go, 100);
}

// lado de um nó: 'l' | 'r' | 't' | 'b'  → ponto na borda + direção normal
export function sidePoint(p, side) {
  switch (side) {
    case 'l': return { x: p.x, y: p.y + p.h / 2, nx: -1, ny: 0 };
    case 'r': return { x: p.x + p.w, y: p.y + p.h / 2, nx: 1, ny: 0 };
    case 't': return { x: p.x + p.w / 2, y: p.y, nx: 0, ny: -1 };
    default: return { x: p.x + p.w / 2, y: p.y + p.h, nx: 0, ny: 1 };
  }
}
// lado mais próximo de um ponto (com margem "magnética" em px de mapa)
export function nearestSide(p, x, y) {
  const c = [['l', p.x, p.y + p.h / 2], ['r', p.x + p.w, p.y + p.h / 2], ['t', p.x + p.w / 2, p.y], ['b', p.x + p.w / 2, p.y + p.h]];
  let best = 'r', bd = Infinity; c.forEach(([s, sx, sy]) => { const d = Math.hypot(sx - x, sy - y); if (d < bd) { bd = d; best = s; } });
  return { side: best, dist: bd };
}
export function connGeom(lay, k) {
  const fl = lay.floats || {};
  const a = lay.pos[k.from] || fl[k.from], b = lay.pos[k.to] || fl[k.to]; if (!a || !b) return null;
  const ac = { x: a.x + a.w / 2, y: a.y + a.h / 2 }, bc = { x: b.x + b.w / 2, y: b.y + b.h / 2 };
  const horiz = Math.abs(bc.x - ac.x) > Math.abs(bc.y - ac.y);
  const autoA = horiz ? (bc.x > ac.x ? 'r' : 'l') : (bc.y > ac.y ? 'b' : 't');
  const autoB = horiz ? (bc.x > ac.x ? 'l' : 'r') : (bc.y > ac.y ? 't' : 'b');
  const P1 = sidePoint(a, k.fromSide || autoA), P2 = sidePoint(b, k.toSide || autoB);
  const dist = Math.hypot(P2.x - P1.x, P2.y - P1.y); const reach = Math.max(40, Math.min(160, dist * 0.45));
  const g = { x1: P1.x, y1: P1.y, c1x: P1.x + P1.nx * reach, c1y: P1.y + P1.ny * reach, c2x: P2.x + P2.nx * reach, c2y: P2.y + P2.ny * reach, x2: P2.x, y2: P2.y };
  if (!k.fromSide && !k.toSide) { const mx = (g.x1 + g.x2) / 2, my = (g.y1 + g.y2) / 2; if (horiz) { g.c1x = mx; g.c1y = g.y1 - 40; g.c2x = mx; g.c2y = g.y2 - 40; } else { g.c1x = g.x1 + 50; g.c1y = my; g.c2x = g.x2 + 50; g.c2y = my; } }
  if (k.c1) { g.c1x += k.c1.dx || 0; g.c1y += k.c1.dy || 0; }
  if (k.c2) { g.c2x += k.c2.dx || 0; g.c2y += k.c2.dy || 0; }
  return g;
}
export function connPath(lay, k) {
  const g = connGeom(lay, k); if (!g) return null;
  return `M ${g.x1} ${g.y1} C ${g.c1x} ${g.c1y} ${g.c2x} ${g.c2y} ${g.x2} ${g.y2}`;
}

// ---------- IA simulada ----------
const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : s);
const low = (s) => (/^[A-ZÀ-Ú][a-zà-ú]/.test(s) ? s[0].toLowerCase() + s.slice(1) : s);
export function aiGenerate(input) {
  const src = String(input || '').trim();
  const lines = src.split('\n').filter((l) => l.trim());
  if (lines.length >= 3) return parseOutline(src);
  if (src.length > 140) {
    const sents = src.replace(/\s+/g, ' ').split(/(?<=[.!?;])\s+/).map((s) => s.trim()).filter((s) => s.length > 3);
    const short = (s, n) => s.replace(/[.!?;:]+$/, '').split(' ').slice(0, n).join(' ');
    const rows = [{ depth: 0, text: short(sents[0], 6) }];
    sents.slice(0, 7).forEach((s) => rows.push({ depth: 1, text: cap(short(s, 6)), note: s }));
    return rows;
  }
  const t = src.replace(/[.!?]+$/, '') || 'Novo tema';
  return [
    { depth: 0, text: cap(t) },
    { depth: 1, text: `O que é ${low(t)}` },
    { depth: 1, text: 'Por que importa' },
    { depth: 2, text: `Exemplo: um caso real em que ${low(t)} fez diferença` },
    { depth: 1, text: 'Como começar' },
    { depth: 2, text: 'Definir o objetivo' },
    { depth: 2, text: 'Levantar o que já existe' },
    { depth: 2, text: 'Fazer um primeiro teste pequeno' },
    { depth: 1, text: 'Erros comuns' },
    { depth: 1, text: 'Como medir o resultado' },
  ];
}
export function aiExpand(n) {
  const t = low(n.text || 'isso');
  if (n.type === 'root') return [{ type: 'concept', text: `Objetivo de ${t}` }, { type: 'concept', text: 'Recursos necessários' }, { type: 'concept', text: 'Obstáculos' }];
  if (n.type === 'concept') return [{ type: 'step', text: `Entender o ponto de partida de ${t}` }, { type: 'step', text: 'Escolher a primeira ação' }, { type: 'step', text: 'Revisar o resultado' }];
  if (n.type === 'note') return [{ type: 'note', text: `Detalhe de ${t}` }, { type: 'note', text: 'Por que isso importa' }, { type: 'example', text: `Um caso prático de ${t}` }];
  if (n.type === 'step') return [{ type: 'substep', text: 'Separar o que é preciso' }, { type: 'substep', text: 'Executar a primeira parte' }, { type: 'substep', text: 'Conferir antes de seguir' }];
  return [];
}
export function aiShorten(text) {
  const t = String(text || '').replace(/\s+/g, ' ').trim();
  const cut = t.split(/[,;:(—–-]\s/)[0].replace(/\b(muito|bastante|realmente|basicamente|simplesmente|praticamente|que é|de fato)\b\s*/gi, '').trim();
  const w = cut.split(' ');
  return w.length > 7 ? w.slice(0, 7).join(' ') + '…' : cut;
}
export function aiNote(n, parent) {
  const t = n.text || 'este item';
  if (n.type === 'root') return `Visão geral de “${t}”. Os galhos principais dividem o tema em partes que podem ser trabalhadas separadamente.`;
  if (n.type === 'concept') return `“${t}” é uma das partes de ${parent ? '“' + parent.text + '”' : 'o tema'}. Vale definir em uma frase o que entra e o que fica de fora.`;
  if (n.type === 'step') return `Para concluir “${t}”, defina quem faz, quando termina e como saber que ficou pronto.`;
  if (n.type === 'substep') return `Detalhe de execução. Se levar mais de um dia, vale virar um passo próprio.`;
  return `Guarde a fonte ou o contexto de “${t}” para consultar depois.`;
}
const words = (s) => (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').split(/[^a-z0-9]+/).filter((w) => w.length >= 4 && !STOP.has(w));
export function aiGroup(nodes, rootId) {
  const first = kidsOf(nodes, rootId);
  const count = {}; first.forEach((n) => new Set(words(n.text)).forEach((w) => (count[w] = (count[w] || []).concat(n.id))));
  const groups = []; const used = new Set();
  Object.entries(count).filter(([, ids]) => ids.length >= 2).sort((a, b) => b[1].length - a[1].length).forEach(([w, ids]) => {
    const free = ids.filter((id) => !used.has(id)); if (free.length < 2) return;
    free.forEach((id) => used.add(id)); groups.push({ label: cap(w), ids: free });
  });
  return groups;
}
export function aiTidy(nodes) {
  const out = { ...nodes }; let changes = 0;
  const rank = { concept: 0, step: 0, substep: 0, example: 1, proof: 2 };
  for (const id in out) {
    const n = out[id]; const t = cap((n.text || '').replace(/\s+/g, ' ').trim());
    if (t !== n.text) { out[id] = { ...n, text: t }; changes++; }
  }
  const parents = new Set(Object.values(out).map((n) => n.parentId).filter(Boolean));
  parents.forEach((pid) => {
    const ks = kidsOf(out, pid); const sorted = [...ks].sort((a, b) => (rank[a.type] ?? 0) - (rank[b.type] ?? 0) || a.order - b.order);
    sorted.forEach((k, i) => { if (ks[i].id !== k.id) changes++; if (k.order !== i + 1) out[k.id] = { ...out[k.id], order: i + 1 }; });
  });
  return { nodes: out, changes };
}
export function aiBalance(nodes, rootId) {
  const size = (id) => 1 + kidsOf(nodes, id).reduce((a, k) => a + size(k.id), 0);
  const first = kidsOf(nodes, rootId).map((n) => ({ n, s: size(n.id) })).sort((a, b) => b.s - a.s);
  const L = [], R = []; let ls = 0, rs = 0;
  first.forEach((x) => { if (rs <= ls) { R.push(x); rs += x.s; } else { L.push(x); ls += x.s; } });
  const seq = []; for (let i = 0; i < Math.max(L.length, R.length); i++) { if (R[i]) seq.push(R[i].n); if (L[i]) seq.push(L[i].n); }
  const out = { ...nodes }; seq.forEach((n, i) => (out[n.id] = { ...out[n.id], order: i + 1 }));
  return out;
}

// domínio autorizado para o embed: exato, ou subdomínio quando allowSubdomains; sem lista ou sem host, nega
export function embedHostAllowed(host, cfg) {
  if (!cfg || !cfg.on) return false;
  const list = (cfg.domains || []).map((d) => String(d).toLowerCase().trim()).filter(Boolean);
  if (!list.length) return false;
  const h = String(host || '').toLowerCase().trim().replace(/^www\./, '');
  if (!h) return false;
  return list.some((d) => h === d || (cfg.allowSubdomains !== false && h.endsWith('.' + d)));
}
// Modelo único de tarefa (usado pelo app e pela camada do mapa)
export function normalizeTask(t) {
  if (!t || typeof t !== 'object') return null;
  const p = Math.max(0, Math.min(100, Math.round(+t.progress || 0)));
  return { ...t, on: !!t.on, progress: p, owner: t.owner || '', due: t.due || '', start: t.start || '', priority: ['p1', 'p2', 'p3'].includes(t.priority) ? t.priority : '', archived: !!t.archived, boardId: t.boardId || null, cardId: t.cardId || null };
}
export function migrateMapTasks(m) {
  if (!m || !m.nodes) return m; let changed = false; const nodes = {};
  for (const [id, n] of Object.entries(m.nodes)) { if (n && n.task) { nodes[id] = { ...n, task: normalizeTask(n.task) }; changed = true; } else nodes[id] = n; }
  return changed ? { ...m, nodes } : m;
}
export function taskState(task) {
  if (!task || !task.on) return 'none';
  if (task.archived) return 'archived';
  const p = task.progress || 0;
  return p >= 100 ? 'done' : p >= 50 ? 'almost' : p > 0 ? 'doing' : 'todo';
}
export function isOverdue(task, now = new Date()) {
  if (!task || !task.on || !task.due || task.archived || (task.progress || 0) >= 100) return false;
  const d = new Date(task.due + 'T23:59:59'); return !isNaN(d) && d < now;
}
export const TASK_COLORS = { todo: '#a1a1aa', doing: '#2f6fdb', almost: '#d9a300', done: '#2f9e44', archived: '#71717a' };
export const TASK_LABELS = { todo: 'não iniciada', doing: 'em andamento', almost: 'quase lá', done: 'concluída', archived: 'arquivada' };
export const PRIORITY_COLORS = { p1: '#c62828', p2: '#d9730d', p3: '#2f6fdb' };
export const OVERDUE_COLOR = '#d92d20';
export function taskAgg(nodes, kidsOf, id) {
  let total = 0, done = 0, sum = 0;
  const walk = (nid) => { (kidsOf[nid] || []).forEach((k) => { const n = nodes[k.id] || nodes[k]; if (!n) return;
    if (n.task && n.task.on && !n.task.archived) { total++; sum += n.task.progress || 0; if ((n.task.progress || 0) >= 100) done++; }
    walk(n.id); }); };
  walk(id);
  return total ? { total, done, avg: Math.round(sum / total) } : null;
}
