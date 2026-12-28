// Layouts do mapa. Todas as arestas usam a mesma forma (M … C …) para animar entre estilos.
export const WIDTH = { note: 220, root: 240, concept: 210, step: 232, substep: 204, example: 232, proof: 232 };
export const PALETTE = [
  [0.6, 0.18, 257], [0.64, 0.17, 35], [0.6, 0.15, 155], [0.58, 0.18, 305], [0.7, 0.15, 75], [0.6, 0.12, 205],
];
export const color = (i, a) => { const [l, c, h] = PALETTE[((i % PALETTE.length) + PALETTE.length) % PALETTE.length]; return a == null ? `oklch(${l} ${c} ${h})` : `oklch(${l} ${c} ${h} / ${a})`; };
export const STYLES = [
  { id: 'radial', label: 'Radial', desc: 'Ideias em arco, passos em lista abaixo' },
  { id: 'mindmap', label: 'Mapa mental', desc: 'Galhos para os dois lados' },
  { id: 'right', label: 'Árvore à direita', desc: 'Tudo cresce para a direita' },
  { id: 'org', label: 'Organograma', desc: 'De cima para baixo, em níveis' },
  { id: 'outline', label: 'Tópicos', desc: 'Lista indentada' },
];
let INDENT = 40, VGAP = 14, HGAP = 56, HG = 56, VG = 12, OG = 24, OVG = 56;

export function childrenMap(nodes) {
  const ch = {};
  for (const id in nodes) { const n = nodes[id]; if (n.parentId == null) continue; (ch[n.parentId] ||= []).push(n); }
  for (const k in ch) ch[k].sort((a, b) => a.order - b.order);
  return ch;
}

function estimateH(n) {
  const w = WIDTH[n.type] || 210;
  if (n.type === 'root') { const cpl = (w - 44) / 9.4; return 36 + Math.max(1, Math.ceil(((n.text || 'Tema central').length + 1) / cpl)) * 24; }
  const fs = n.type === 'substep' ? 12.5 : 14;
  const extra = n.type === 'step' ? 9 : 0;
  const pad = n.type === 'example' || n.type === 'proof' ? 52 : 30;
  const cpl = (w - pad) / (fs * 0.52);
  const lines = Math.max(1, Math.ceil(((n.text || '').length + extra + 1) / (cpl * 0.92)));
  let h = (n.type === 'substep' ? 16 : 22) + lines * (fs * 1.45);
  // linha de indicadores (tarefa/responsável/%/prioridade, links, anexos, nota, comentários) acrescenta altura
  const hasTask = n.task && n.task.on;
  const hasInd = hasTask || (n.links && n.links.length) || (n.files && n.files.length) || n.note || (n.comments && n.comments.length) || (n.reactions && Object.keys(n.reactions).length);
  if (hasInd) h += 26;
  return h;
}

export function computeLayout(nodes, rootId, heights = {}, style = 'radial', opts = {}) {
  const sv = opts.spaceV ?? 1, sh = opts.spaceH ?? 1;
  INDENT = 40 * sh; VGAP = 14 * sv; HGAP = 56 * sh; HG = 56 * sh; VG = 12 * sv; OG = 24 * sh; OVG = 56 * sv;
  const ch = childrenMap(nodes);
  const kids = (id) => ch[id] || [];
  const widths = opts.widths || {};
  const wOf = (n) => { const max = WIDTH[n.type] || 210; if (n.type === 'root') return max; const w = widths[n.id]; return w ? Math.min(max, Math.max(60, w + 8)) : max; };
  const size = (n) => ({ w: wOf(n), h: heights[n.id] || estimateH(n) });
  const pos = {}, edges = [];
  const root = nodes[rootId];
  const rs = size(root);
  const first = kids(rootId);
  const branchOf = {};
  first.forEach((f, i) => { const walk = (id) => { branchOf[id] = i; kids(id).forEach((c) => walk(c.id)); }; walk(f.id); });

  const setPos = (id, x, y, depth) => {
    const s = size(nodes[id]);
    pos[id] = { x, y, w: s.w, h: s.h, depth, branch: id === rootId ? -1 : branchOf[id], color: id === rootId ? '#18181b' : color(branchOf[id]), stepNo: 0 };
  };
  const C = (x1, y1, a, b, c, d, x2, y2) => `M ${x1} ${y1} C ${a} ${b} ${c} ${d} ${x2} ${y2}`;
  const edge = (id, d, depth, meta) => edges.push({ id, d, meta, color: color(branchOf[id], depth <= 1 ? 0.75 : 0.45), w: depth <= 1 ? 2 : 1.5 });

  // árvore indentada (radial e tópicos)
  const indent = (n, x, y, depth) => {
    setPos(n.id, x, y, depth);
    const p = pos[n.id];
    let cy = y + p.h + VGAP;
    for (const c of kids(n.id)) {
      cy = indent(c, x + INDENT, cy, depth + 1);
      const q = pos[c.id], tx = p.x + (depth === 0 ? 26 : 18), ty = q.y + Math.min(q.h / 2, 22);
      edge(c.id, C(tx, p.y + p.h, tx, ty, tx, ty, q.x, ty), depth + 1, { k: 'indent', p: n.id, txo: depth === 0 ? 26 : 18 });
    }
    return cy;
  };
  const indentW = (id) => { let m = wOf(nodes[id]); for (const c of kids(id)) m = Math.max(m, INDENT + indentW(c.id)); return m; };

  // árvore horizontal (dir 1 = direita, -1 = esquerda)
  const hh = {};
  const subH = (id) => {
    if (hh[id] != null) return hh[id];
    const k = kids(id); const kh = k.reduce((a, c) => a + subH(c.id), 0) + Math.max(0, k.length - 1) * VG;
    return (hh[id] = Math.max(size(nodes[id]).h, kh));
  };
  const horiz = (n, ax, top, depth, dir) => {
    const s = size(n), H = subH(n.id);
    const nx = dir > 0 ? ax : ax - s.w, ny = top + (H - s.h) / 2;
    setPos(n.id, nx, ny, depth);
    const k = kids(n.id); const kh = k.reduce((a, c) => a + subH(c.id), 0) + Math.max(0, k.length - 1) * VG;
    let cy = top + (H - kh) / 2;
    for (const c of k) {
      horiz(c, dir > 0 ? nx + s.w + HG : nx - HG, cy, depth + 1, dir);
      cy += subH(c.id) + VG;
      const q = pos[c.id], x1 = dir > 0 ? nx + s.w : nx, y1 = ny + s.h / 2, x2 = dir > 0 ? q.x : q.x + q.w, y2 = q.y + q.h / 2, mx = (x1 + x2) / 2;
      edge(c.id, C(x1, y1, mx, y1, mx, y2, x2, y2), depth + 1, { k: 'horiz', p: n.id, dir });
    }
  };

  // organograma
  const ww = {};
  const subW = (id) => {
    if (ww[id] != null) return ww[id];
    const k = kids(id); const kw = k.reduce((a, c) => a + subW(c.id), 0) + Math.max(0, k.length - 1) * OG;
    return (ww[id] = Math.max(size(nodes[id]).w, kw));
  };
  const org = (n, left, y, depth) => {
    const s = size(n), W = subW(n.id), nx = left + (W - s.w) / 2;
    setPos(n.id, nx, y, depth);
    const k = kids(n.id); const kw = k.reduce((a, c) => a + subW(c.id), 0) + Math.max(0, k.length - 1) * OG;
    let cx = left + (W - kw) / 2; const rowY = y + s.h + OVG;
    for (const c of k) {
      org(c, cx, rowY, depth + 1);
      cx += subW(c.id) + OG;
      const q = pos[c.id], x1 = nx + s.w / 2, y1 = y + s.h, x2 = q.x + q.w / 2, y2 = q.y, my = (y1 + y2) / 2;
      edge(c.id, C(x1, y1, x1, my, x2, my, x2, y2), depth + 1, { k: 'org', p: n.id });
    }
  };

  if (style === 'org') org(root, -subW(rootId) / 2, -rs.h / 2, 0);
  else if (style === 'right') horiz(root, -rs.w / 2, -subH(rootId) / 2, 0, 1);
  else if (style === 'outline') indent(root, -rs.w / 2, -rs.h / 2, 0);
  else if (style === 'mindmap') {
    setPos(rootId, -rs.w / 2, -rs.h / 2, 0);
    const R = first.filter((_, i) => i % 2 === 0), L = first.filter((_, i) => i % 2 === 1);
    const side = (list, dir) => {
      const total = list.reduce((a, f) => a + subH(f.id), 0) + Math.max(0, list.length - 1) * 24;
      let top = -total / 2;
      for (const f of list) {
        horiz(f, dir > 0 ? rs.w / 2 + 80 : -rs.w / 2 - 80, top, 1, dir);
        top += subH(f.id) + 24;
        const q = pos[f.id], x1 = dir > 0 ? rs.w / 2 : -rs.w / 2, y1 = 0, x2 = dir > 0 ? q.x : q.x + q.w, y2 = q.y + q.h / 2, mx = (x1 + x2) / 2;
        edge(f.id, C(x1, y1, mx, y1, mx, y2, x2, y2), 1, { k: 'horiz', p: rootId, dir });
      }
    };
    side(R, 1); side(L, -1);
  } else {
    setPos(rootId, -rs.w / 2, -rs.h / 2, 0);
    const widths = first.map((f) => indentW(f.id));
    const T = widths.reduce((a, b) => a + b, 0) + HGAP * Math.max(0, first.length - 1);
    const A = Math.min(170, 50 * first.length);
    let left = -T / 2;
    first.forEach((f, i) => {
      const fw = wOf(f);
      const t = T > 0 ? Math.max(-1, Math.min(1, (left + fw / 2) / (T / 2))) : 0;
      indent(f, left, rs.h / 2 + 70 + A * (1 - t * t), 1);
      const q = pos[f.id], sy = rs.h / 2, tx = q.x + q.w / 2, ty = q.y, my = (sy + ty) / 2;
      edge(f.id, C(0, sy, 0, my, tx, my, tx, ty), 1, { k: 'radial', p: rootId });
      left += widths[i] + HGAP;
    });
  }

  // deslocamentos manuais: movem o nó e toda a subárvore
  const anchorY = (q) => (opts.textAnchor ? q.y + Math.min(q.h / 2, opts.textAnchor) : q.y + q.h / 2);
  const off = opts.offsets || {};
  const shift = (id, dx, dy) => { const p = pos[id]; if (!p) return; p.x += dx; p.y += dy; p.moved = true; kids(id).forEach((c) => shift(c.id, dx, dy)); };
  for (const id in off) { const o = off[id]; if (pos[id] && o && (o.dx || o.dy)) shift(id, o.dx || 0, o.dy || 0); }
  // rederiva as arestas a partir das posições finais
  // encaixe: filho quase na altura do pai é alinhado exatamente (leva a subárvore junto)
  if (opts.snap !== false) edges.forEach((e) => {
    const m = e.meta; if (!m || m.k !== 'horiz') return; const p = pos[m.p], q = pos[e.id]; if (!p || !q) return;
    const py = m.p === rootId ? p.y + p.h / 2 : anchorY(p), qy = anchorY(q); const dy = py - qy;
    if (dy !== 0 && Math.abs(dy) <= 8) shift(e.id, 0, dy);
  });
  // margem mínima garantida (ÚLTIMO ajuste de posição, depois do snap): irmãos empilhados na vertical nunca encostam/sobrepõem
  const MIN_GAP = 14;
  for (const pid in ch) {
    const sibs = ch[pid].filter((c) => pos[c.id] && c.id !== '__ghost');
    if (sibs.length < 2) continue;
    const xs = sibs.map((c) => pos[c.id].x), ys = sibs.map((c) => pos[c.id].y);
    const spanX = Math.max(...xs) - Math.min(...xs), spanY = Math.max(...ys) - Math.min(...ys);
    if (spanY < spanX) continue; // só corrige quando os filhos estão empilhados na vertical
    const ord = sibs.sort((a, b) => pos[a.id].y - pos[b.id].y);
    for (let i = 1; i < ord.length; i++) {
      const prev = pos[ord[i - 1].id], cur = pos[ord[i].id];
      const need = prev.y + prev.h + MIN_GAP - cur.y;
      if (need > 0) shift(ord[i].id, 0, need);
    }
  }
  edges.forEach((e) => {
    const m = e.meta; if (!m) return; const p = pos[m.p], q = pos[e.id]; if (!p || !q) return;
    if (m.k === 'indent') { const tx = p.x + m.txo, ty = q.y + Math.min(q.h / 2, 22); e.d = C(tx, p.y + p.h, tx, ty, tx, ty, q.x, ty); }
    else if (m.k === 'horiz') { const dir = q.x + q.w / 2 >= p.x + p.w / 2 ? 1 : -1; const x1 = dir > 0 ? p.x + p.w : p.x, y1 = m.p === rootId ? p.y + p.h / 2 : anchorY(p), x2 = dir > 0 ? q.x : q.x + q.w, y2 = anchorY(q);
      // tronco único por pai: dobra a uma distância fixa do pai, nunca no meio variável
      const gap = m.p === rootId ? 80 : HG; const room = Math.abs(x2 - x1); const trunk = x1 + dir * (room >= gap / 2 + 6 ? gap / 2 : Math.max(6, room / 2));
      e.d = C(x1, y1, trunk, y1, trunk, y2, x2, y2); }
    else if (m.k === 'org') { const x1 = p.x + p.w / 2, y1 = p.y + p.h, x2 = q.x + q.w / 2, y2 = q.y; const room = y2 - y1; const my = y1 + (room >= OVG / 2 + 6 ? OVG / 2 : Math.max(6, room / 2)); e.d = C(x1, y1, x1, my, x2, my, x2, y2); }
    else if (m.k === 'radial') { const sy = p.y + p.h, sx = p.x + p.w / 2, tx = q.x + q.w / 2, ty = q.y, my = (sy + ty) / 2; e.d = C(sx, sy, sx, my, tx, my, tx, ty); }
  });
  for (const pid in ch) { let k = 0; for (const c of ch[pid]) if (c.type === 'step' && c.id !== '__ghost' && pos[c.id]) pos[c.id].stepNo = ++k; }

  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const id in pos) { const p = pos[id]; x0 = Math.min(x0, p.x); y0 = Math.min(y0, p.y); x1 = Math.max(x1, p.x + p.w); y1 = Math.max(y1, p.y + p.h); }
  return { pos, edges, children: ch, bounds: { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } };
}
