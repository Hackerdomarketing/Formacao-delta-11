// Formatos de exportação além de PNG/Markdown/Texto (que já vivem em features.js).
import { makeZip } from './zip.js';
import { toMarkdown } from './features.js';

const kidsOf = (nodes, id) => Object.values(nodes).filter((n) => n.parentId === id).sort((a, b) => a.order - b.order);
const esc = (s) => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const plain = (s) => String(s || '').replace(/\*\*|__|~~|\*/g, '');

function subset(m, opts = {}) {
  if (opts.scope !== 'branch' || !opts.branchId || !m.nodes[opts.branchId]) return { nodes: m.nodes, rootId: m.rootId };
  const nodes = {}; const walk = (id) => { nodes[id] = m.nodes[id]; kidsOf(m.nodes, id).forEach((k) => walk(k.id)); };
  walk(opts.branchId);
  return { nodes, rootId: opts.branchId };
}
function rowsOf(sub) {
  const rows = []; const walk = (id, depth) => { const n = sub.nodes[id]; if (!n) return; rows.push({ id, depth, n }); kidsOf(sub.nodes, id).forEach((k) => walk(k.id, depth + 1)); };
  walk(sub.rootId, 0); return rows;
}

export function toOPML(m, opts = {}) {
  const sub = subset(m, opts);
  const attrOf = (n) => { const a = [`text="${esc(plain(n.text))}"`]; if (opts.notes !== false && n.note) a.push(`_note="${esc(n.note)}"`); return a.join(' '); };
  const walk = (id, depth) => {
    const n = sub.nodes[id]; const kids = kidsOf(sub.nodes, id); const pad = '  '.repeat(depth);
    if (!kids.length) return `${pad}<outline ${attrOf(n)}/>`;
    return `${pad}<outline ${attrOf(n)}>\n${kids.map((k) => walk(k.id, depth + 1)).join('\n')}\n${pad}</outline>`;
  };
  return `<?xml version="1.0" encoding="UTF-8"?>\n<opml version="2.0"><head><title>${esc(plain(m.title))}</title></head><body>\n${walk(sub.rootId, 1)}\n</body></opml>\n`;
}

export function toFreemind(m, opts = {}) {
  const sub = subset(m, opts);
  const walk = (id) => {
    const n = sub.nodes[id]; const kids = kidsOf(sub.nodes, id);
    const note = opts.notes !== false && n.note ? `<richcontent TYPE="NOTE"><html><body>${n.note.split('\n').map((l) => `<p>${esc(l)}</p>`).join('')}</body></html></richcontent>` : '';
    return `<node TEXT="${esc(plain(n.text))}"${n.color ? ` COLOR="${n.color}"` : ''}>${note}${kids.map((k) => walk(k.id)).join('')}</node>`;
  };
  return `<map version="1.0.1">\n${walk(sub.rootId)}\n</map>\n`;
}

export function toRamificaJson(m, opts = {}) {
  const sub = subset(m, opts); const branch = opts.scope === 'branch';
  const nodes = opts.notes === false ? Object.fromEntries(Object.entries(sub.nodes).map(([id, n]) => [id, { ...n, note: '' }])) : sub.nodes;
  const stickies = branch ? [] : (m.stickies || []);
  const ids = new Set([...Object.keys(nodes), ...stickies.map((s) => s.id)]);
  const conns = (m.conns || []).filter((c) => ids.has(c.from) && ids.has(c.to));
  const offsets = Object.fromEntries(Object.entries(m.offsets || {}).filter(([id]) => nodes[id]));
  const payload = { format: 'ramifica', version: 2, title: m.title, method: m.method, style: m.style, theme: m.theme, visual: m.visual || m.theme, visualNome: m.visualNome || undefined, author: m.author || '', tags: m.tags || [], rootId: sub.rootId, nodes, conns, stickies, stickers: branch ? [] : (m.stickers || []), offsets, layoutOpts: m.layoutOpts || {}, board: m.board || null, exportedAt: new Date().toISOString() };
  return JSON.stringify(payload, null, 2);
}

const DOCX_STYLES = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:pPr><w:spacing w:after="240"/></w:pPr><w:rPr><w:b/><w:sz w:val="44"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:spacing w:before="240" w:after="120"/></w:pPr><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:pPr><w:spacing w:before="200" w:after="100"/></w:pPr><w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:pPr><w:spacing w:before="160" w:after="80"/></w:pPr><w:rPr><w:b/><w:sz w:val="24"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading4"><w:name w:val="heading 4"/><w:pPr><w:spacing w:before="120" w:after="60"/></w:pPr><w:rPr><w:b/><w:i/><w:sz w:val="22"/></w:rPr></w:style>
</w:styles>`;
export function docxBlob(m, opts = {}) {
  const sub = subset(m, opts); const rows = rowsOf(sub);
  const styleFor = (d) => ['Title', 'Heading1', 'Heading2', 'Heading3', 'Heading4'][Math.min(d, 4)];
  const paras = [];
  rows.forEach((r) => {
    paras.push(`<w:p><w:pPr><w:pStyle w:val="${styleFor(r.depth)}"/></w:pPr><w:r><w:t xml:space="preserve">${esc(plain(r.n.text))}</w:t></w:r></w:p>`);
    if (opts.notes !== false && r.n.note) r.n.note.split('\n').forEach((line) => {
      paras.push(`<w:p><w:pPr><w:ind w:left="${(r.depth + 1) * 360}"/><w:rPr><w:i/><w:color w:val="666666"/></w:rPr></w:pPr><w:r><w:rPr><w:i/><w:color w:val="666666"/></w:rPr><w:t xml:space="preserve">${esc(line)}</w:t></w:r></w:p>`);
    });
  });
  const doc = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>${paras.join('')}<w:sectPr/></w:body></w:document>`;
  const contentTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>`;
  const rootRels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>`;
  const docRels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`;
  const core = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>${esc(plain(m.title))}</dc:title><dc:creator>${esc(m.author || '')}</dc:creator></cp:coreProperties>`;
  return makeZip([
    { name: '[Content_Types].xml', data: contentTypes },
    { name: '_rels/.rels', data: rootRels },
    { name: 'docProps/core.xml', data: core },
    { name: 'word/document.xml', data: doc },
    { name: 'word/styles.xml', data: DOCX_STYLES },
    { name: 'word/_rels/document.xml.rels', data: docRels },
  ]);
}

const colLetter = (i) => (i < 26 ? String.fromCharCode(65 + i) : String.fromCharCode(64 + Math.floor(i / 26)) + String.fromCharCode(65 + (i % 26)));
export function xlsxBlob(m, opts = {}) {
  const sub = subset(m, opts); const rows = rowsOf(sub);
  const bo = opts.boardOf || (() => ['', '']);
  const header = ['Nível', 'Texto', 'Tarefa', 'Responsável', 'Prazo', 'Progresso (%)', 'Prioridade', 'Quadro', 'Coluna', 'Nota'];
  const data = rows.map((r) => { const t = r.n.task; const q = t && t.on ? bo(r.n) : ['', ''];
    return [r.depth, plain(r.n.text), t && t.on ? 'Sim' : 'Não', (t && t.owner) || '', (t && t.due) || '', t && t.on ? (t.progress || 0) : '', t && t.priority ? t.priority.toUpperCase() : '', q[0], q[1], opts.notes !== false ? (r.n.note || '').replace(/\n/g, ' ') : ''];
  });
  return tableXlsx(header, data, 'Mapa');
}

export function tableXlsx(header, data, sheetName) {
  const rowXml = (arr, ri) => `<row r="${ri}">${arr.map((v, ci) => { const ref = colLetter(ci) + ri; return typeof v === 'number' ? `<c r="${ref}"><v>${v}</v></c>` : `<c r="${ref}" t="inlineStr"><is><t xml:space="preserve">${esc(String(v))}</t></is></c>`; }).join('')}</row>`;
  const sheetRows = [rowXml(header, 1)].concat(data.map((r, i) => rowXml(r, i + 2))).join('');
  const sheet = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>${sheetRows}</sheetData></worksheet>`;
  const workbook = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="${esc(String(sheetName || 'Planilha').slice(0, 31))}" sheetId="1" r:id="rId1"/></sheets></workbook>`;
  const wbRels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>`;
  const contentTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>`;
  const rootRels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`;
  return makeZip([
    { name: '[Content_Types].xml', data: contentTypes },
    { name: '_rels/.rels', data: rootRels },
    { name: 'xl/workbook.xml', data: workbook },
    { name: 'xl/_rels/workbook.xml.rels', data: wbRels },
    { name: 'xl/worksheets/sheet1.xml', data: sheet },
  ]);
}

// Zip com content.json — estrutura básica de tópicos (não é o pacote .xmind completo)
export function xmindBlob(m, opts = {}) {
  const sub = subset(m, opts); let n = 0; const nid = () => 'rf' + (n++);
  const toTopic = (id) => {
    const nd = sub.nodes[id]; const kids = kidsOf(sub.nodes, id);
    const topic = { id: nid(), title: plain(nd.text) || '' };
    if (opts.notes !== false && nd.note) topic.notes = { plain: { content: nd.note } };
    if (kids.length) topic.children = { attached: kids.map((k) => toTopic(k.id)) };
    return topic;
  };
  const content = [{ id: nid(), title: 'Mapa', rootTopic: toTopic(sub.rootId) }];
  return makeZip([
    { name: 'content.json', data: JSON.stringify(content) },
    { name: 'manifest.json', data: JSON.stringify({ 'file-entries': { 'content.json': {} } }) },
  ]);
}

export function textbundleBlob(m, opts = {}, name = 'mapa') {
  const md = toMarkdown(m, opts);
  const info = { version: 2, type: 'net.daringfireball.markdown', creatorIdentifier: 'app.ramifica' };
  const base = `${name}.textbundle`;
  return makeZip([{ name: `${base}/text.md`, data: md }, { name: `${base}/info.json`, data: JSON.stringify(info, null, 2) }]);
}

export function htmlStandalone(m, pngDataUrl, opts = {}) {
  const title = esc(plain(m.title || 'Mapa'));
  const author = m.author ? esc(m.author) : '';
  return `<!doctype html><html><head><meta charset="utf-8"><title>${title}</title><style>
body{margin:0;background:#f4f4f5;font-family:system-ui,sans-serif;display:flex;flex-direction:column;align-items:center;padding:32px 16px;min-height:100vh}
h1{font-size:20px;margin:0 0 4px}
.meta{color:#71717a;font-size:13px;margin-bottom:20px}
img{max-width:100%;box-shadow:0 8px 30px rgba(0,0,0,.12);border-radius:8px;background:#fff}
footer{color:#a1a1aa;font-size:11.5px;margin-top:20px}
</style></head><body><h1>${title}</h1><div class="meta">${author ? author + ' · ' : ''}exportado do Ramifica</div><img src="${pngDataUrl}" alt="${title}"><footer>Gerado em ${new Date().toLocaleDateString('pt-BR')}</footer></body></html>`;
}

// SVG vetorial fiel ao layout e à paleta do estilo (simplifica preenchimentos decorativos das famílias ilustradas)
export function toSVG(m, lay, S, SS, FE, opts = {}) {
  const b = lay.bounds, pad = 56; const W = b.w + pad * 2, H = b.h + pad * 2; const dx = pad - b.x, dy = pad - b.y;
  const mc = document.createElement('canvas').getContext('2d');
  const parts = [`<rect x="0" y="0" width="${W}" height="${H}" fill="${S.bg.color}"/>`, `<g transform="translate(${dx},${dy})">`];
  (lay.edges || []).forEach((e) => {
    const p = lay.pos[e.id]; const n = lay.nodes && lay.nodes[e.id]; if (!p || e.id === '__ghost') return;
    const ns = (n && n.style) || {};
    const col = ns.lineColor || SS.edgeStroke(S, p.branch, p.depth, n && n.color);
    const lw = ns.lineWidth || SS.edgeWidth(S, p.depth);
    const d = SS.reshape(e.d, S.line.shape, e.id);
    parts.push(`<path d="${d}" fill="none" stroke="${col}" stroke-width="${lw}" stroke-linecap="round" stroke-linejoin="round"${S.line.dash || ns.lineDash ? ` stroke-dasharray="${lw * 4} ${lw * 3}"` : ''}/>`);
  });
  if (FE && !(opts.scope === 'branch')) (m.conns || []).forEach((k) => { const d = FE.connPath(lay, k); if (!d) return; const col = k.color || S.text.muted; const lw = k.width || 1.5; parts.push(`<path d="${d}" fill="none" stroke="${col}" stroke-width="${lw}" stroke-dasharray="6 5"/>`); });
  for (const id in lay.pos) {
    const p = lay.pos[id]; const n = (lay.nodes || m.nodes)[id]; if (!n || id === '__ghost') continue;
    const box = SS.nodeBox(S, n, { depth: p.depth, branch: p.branch }); const st = n.style || {};
    const r = typeof box.borderRadius === 'number' ? Math.min(box.borderRadius, p.h / 2) : 12;
    const solidBg = (v) => (v && typeof v === 'string' && !/gradient|transparent|^none/.test(v) ? v : 'none');
    const bm = String(box.border || '').match(/([\d.]+)px \w+ (.+)$/);
    parts.push(`<rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="${r}" fill="${solidBg(box.background)}"${bm && parseFloat(bm[1]) > 0 ? ` stroke="${bm[2]}" stroke-width="${parseFloat(bm[1])}"` : ''}/>`);
    const fs = parseFloat(st.size || box.fontSize) || 14;
    const fam = (st.font ? SS.fontCss(st.font) : box.fontFamily) || 'sans-serif';
    const weight = st.bold ? 700 : (st.weight || box.fontWeight || 400);
    const color = st.textColor || box.color || '#18181b';
    let text = (n.emoji ? n.emoji + ' ' : '') + plain(n.text || '').replace(/\n/g, ' ');
    if (S.text.caps && n.type !== 'root') text = text.toUpperCase();
    const root = n.type === 'root'; const px = root ? 22 : 14; const maxW = Math.max(20, p.w - px * 2); const lh = fs * 1.4;
    mc.font = `${st.italic ? 'italic ' : ''}${weight} ${fs}px ${fam}`;
    const words = text.split(/\s+/).filter(Boolean); const lines = []; let line = '';
    words.forEach((w) => { const t = line ? line + ' ' + w : w; if (mc.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t; });
    if (line) lines.push(line);
    const top = p.y + (p.h - lines.length * lh) / 2 + lh * 0.78;
    lines.forEach((l, i) => { const lw2 = mc.measureText(l).width; const lx = root ? p.x + (p.w - lw2) / 2 : p.x + px;
      parts.push(`<text x="${lx.toFixed(1)}" y="${(top + i * lh).toFixed(1)}" font-family="${esc(fam)}" font-size="${fs}" font-weight="${weight}" fill="${color}"${st.italic ? ' font-style="italic"' : ''}>${esc(l)}</text>`); });
  }
  parts.push('</g>');
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${parts.join('')}</svg>`;
}
