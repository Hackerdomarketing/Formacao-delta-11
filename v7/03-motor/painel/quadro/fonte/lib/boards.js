// Quadros (kanban). Item próprio da tela inicial, ao lado dos mapas.
import { camposDoVisual, corSegura } from './visual-guardado.js';
export const BOARD_TEMPLATES = [
  { id: 'kanban', name: 'Kanban simples', desc: 'A fazer, Fazendo, Feito', cols: [['A fazer', '#a1a1aa'], ['Fazendo', '#2f6fdb'], ['Feito', '#2f9e44', true]] },
  { id: 'review', name: 'Com revisão', desc: 'Aberto, Em andamento, Revisão, Feito', cols: [['Aberto', '#a1a1aa'], ['Em andamento', '#2f6fdb'], ['Revisão', '#d9a300'], ['Feito', '#2f9e44', true]] },
  { id: 'content', name: 'Produção de conteúdo', desc: 'Ideias, Roteiro, Gravação, Edição, Publicado', cols: [['Ideias', '#7c3aed'], ['Roteiro', '#2f6fdb'], ['Gravação', '#db2777'], ['Edição', '#d9a300'], ['Publicado', '#2f9e44', true]] },
  { id: 'blank', name: 'Em branco', desc: 'Uma coluna para começar', cols: [['Nova coluna', '#a1a1aa']] },
];

export function makeBoard(tplId, uid, by, folder, title) {
  const t = BOARD_TEMPLATES.find((x) => x.id === tplId) || BOARD_TEMPLATES[0];
  return {
    id: uid('bd'), kind: 'board', title: title || (t.id === 'blank' ? 'Quadro sem título' : t.name), author: by || '', folder: folder || null, tags: [],
    sections: t.cols.map(([name, color, done]) => ({ id: uid('sc'), name, color, limit: null, doneAt100: !!done, collapsed: false, autos: [] })),
    cards: [], defaultFor: [], share: { link: false, people: [] }, updatedAt: Date.now(), deletedAt: null,
  };
}

export function sampleBoards(uid) {
  const b = makeBoard('review', uid, 'Ana Souza', null, 'Lançamento do curso');
  b.tags = ['lançamento'];
  return [b];
}

export function isBoard(item) { return !!item && item.kind === 'board'; }

export function boardStats(b) {
  const bySec = {}; (b.sections || []).forEach((s) => { bySec[s.id] = 0; });
  (b.cards || []).forEach((c) => { if (bySec[c.section] != null) bySec[c.section]++; });
  return { total: (b.cards || []).length, bySec };
}

export const COL_COLORS = ['#a1a1aa', '#2f6fdb', '#2f9e44', '#d9a300', '#db2777', '#7c3aed'];
const OWN_KEYS = ['text', 'note', 'owner', 'due', 'start', 'priority', 'progress', 'progressManual', 'prevProgress', 'checklist', 'comments', 'subtasks', 'time', 'watchers'];
export const emptyOwn = (text) => ({ text: text || '', note: '', owner: '', due: '', start: '', priority: '', progress: 0, progressManual: false, prevProgress: null, checklist: [], comments: [], subtasks: [], time: null, watchers: [] });

export function cardsOf(b, sectionId, opts = {}) {
  return (b.cards || []).filter((c) => c.section === sectionId && (opts.showArchived || !c.archived)).sort((x, y) => (x.order || 0) - (y.order || 0));
}
// data: { own } para cartão solto ou { ref: { mapId, nodeId } } para ligado. O novo cartão fica no fim de b.cards.
export function addCard(b, sectionId, data, uid, by) {
  const col = cardsOf(b, sectionId, { showArchived: true }); const order = col.length ? Math.max(...col.map((c) => c.order || 0)) + 1 : 0;
  const card = { id: uid('cd'), section: sectionId, order, archived: false, tags: [], ref: data.ref || null, own: data.ref ? null : { ...emptyOwn(), ...(data.own || {}) }, createdAt: Date.now(), by: by || '' };
  return { ...b, cards: [...(b.cards || []), card] };
}
export function moveCard(b, cardId, toSection, toIndex) {
  const c = (b.cards || []).find((x) => x.id === cardId); if (!c || !b.sections.some((s) => s.id === toSection)) return { board: b, enteredSection: null };
  const from = c.section; const dest = cardsOf(b, toSection, { showArchived: true }).filter((x) => x.id !== cardId);
  const i = Math.max(0, Math.min(toIndex == null ? dest.length : toIndex, dest.length)); dest.splice(i, 0, c);
  const ord = {}; dest.forEach((x, k) => { ord[x.id] = k; });
  if (from !== toSection) cardsOf(b, from, { showArchived: true }).filter((x) => x.id !== cardId).forEach((x, k) => { ord[x.id] = k; });
  const cards = b.cards.map((x) => (x.id in ord ? { ...x, order: ord[x.id], section: x.id === cardId ? toSection : x.section } : x));
  return { board: { ...b, cards }, enteredSection: from !== toSection ? toSection : null };
}
export function updateCardOwn(b, cardId, patch) {
  const p = {}; OWN_KEYS.forEach((k) => { if (k in patch) p[k] = patch[k]; });
  return { ...b, cards: b.cards.map((c) => (c.id === cardId && c.own ? { ...c, own: { ...c.own, ...p } } : c)) };
}
export function archiveCard(b, cardId, on) { return { ...b, cards: b.cards.map((c) => (c.id === cardId ? { ...c, archived: !!on } : c)) }; }
export function deleteCard(b, cardId) { return { ...b, cards: (b.cards || []).filter((c) => c.id !== cardId) }; }
export function addSection(b, afterId, uid) {
  const s = { id: uid('sc'), name: 'Nova coluna', color: COL_COLORS[0], limit: null, doneAt100: false, collapsed: false, autos: [] };
  const i = b.sections.findIndex((x) => x.id === afterId); const sections = [...b.sections]; sections.splice(i < 0 ? sections.length : i + 1, 0, s);
  return { ...b, sections };
}
export function updateSection(b, id, patch) {
  const p = { ...patch }; if ('name' in p) { p.name = String(p.name || '').trim(); if (!p.name) delete p.name; }
  if ('limit' in p) p.limit = p.limit === '' || p.limit == null || isNaN(+p.limit) ? null : Math.max(0, Math.round(+p.limit));
  return { ...b, sections: b.sections.map((s) => (s.id === id ? { ...s, ...p } : s)) };
}
export function moveSection(b, id, toIndex) {
  const s = b.sections.find((x) => x.id === id); if (!s) return b; const rest = b.sections.filter((x) => x.id !== id);
  rest.splice(Math.max(0, Math.min(toIndex, rest.length)), 0, s); return { ...b, sections: rest };
}
export function deleteSection(b, id) {
  if (b.sections.length <= 1) return b; const rest = b.sections.filter((x) => x.id !== id); if (rest.length === b.sections.length) return b;
  const to = rest[0].id; let base = cardsOf(b, to, { showArchived: true }).length;
  const moved = cardsOf(b, id, { showArchived: true }); const ord = {}; moved.forEach((c) => { ord[c.id] = base++; });
  return { ...b, sections: rest, cards: b.cards.map((c) => (c.id in ord ? { ...c, section: to, order: ord[c.id] } : c)) };
}
export function overLimit(b, sectionId) { const s = b.sections.find((x) => x.id === sectionId); return !!s && s.limit != null && cardsOf(b, sectionId).length > s.limit; }

// Leitura unificada: mesmo formato para cartão ligado (verdade no nó) e solto (verdade em card.own).
export function cardView(card, maps, F) {
  const base = { id: card.id, section: card.section, archived: !!card.archived, tags: card.tags || [], relations: card.relations || [], activity: card.activity || [], attach: 0, linked: !!card.ref, mapId: null, nodeId: null, mapTitle: '', missing: false, hidden: false };
  let d;
  if (card.ref) {
    const m = (maps || []).find((x) => x.id === card.ref.mapId); const n = m && m.nodes[card.ref.nodeId];
    base.mapId = card.ref.mapId; base.nodeId = card.ref.nodeId; base.mapTitle = m ? m.title : '';
    if (m && !m.deletedAt && !n) base.hidden = true; // nó apagado nesta sessão: some e volta se o mapa desfizer
    if (!m || m.deletedAt || !n) { base.missing = true; d = { ...emptyOwn(n ? n.text : 'Origem removida') }; }
    else {
      const t = n.task || {};
      d = { text: n.text || '', note: n.note || '', owner: t.owner || '', due: t.due || '', start: t.start || '', priority: t.priority || '', progress: t.progress || 0, progressManual: !!t.progressManual, prevProgress: t.prevProgress == null ? null : t.prevProgress,
        checklist: Array.isArray(t.checklist) ? t.checklist : [], subtasks: Array.isArray(t.subtasks) ? t.subtasks : [], time: t.time || null, watchers: Array.isArray(t.watchers) ? t.watchers : [], comments: n.comments || [] };
      base.attach = (n.links || []).length + (n.files || []).length;
    }
  } else d = { ...emptyOwn(), ...(card.own || {}) };
  const task = { on: true, progress: d.progress, due: d.due, archived: base.archived };
  return { ...base, ...d, state: F ? F.taskState(task) : 'todo', overdue: F ? F.isOverdue(task) : false };
}
export function chkProgress(list) { return list.length ? Math.round(list.filter((x) => x.done).length / list.length * 100) : null; }

// Automações por coluna: devolve o patch a aplicar quando um cartão entra na coluna.
export const AUTO_LABELS = { done: 'Marcar concluída', owner: 'Definir responsável', due: 'Definir prazo' };
export function runAutos(section, view, now = new Date()) {
  const p = {}; const msgs = [];
  (section && section.autos || []).forEach((r) => {
    if (r.type === 'done' && (view.progress || 0) < 100) { p.progress = 100; p.prevProgress = view.progress || 0; msgs.push('marcado como concluído'); }
    if (r.type === 'owner' && r.value && view.owner !== r.value) { p.owner = r.value; msgs.push('responsável ' + r.value); }
    if (r.type === 'due' && r.value !== '' && r.value != null) { const d = new Date(now.getTime() + Math.max(0, +r.value || 0) * 864e5); const s = d.toLocaleDateString('sv'); p.due = s; msgs.push('prazo definido para ' + s.slice(8, 10) + '/' + s.slice(5, 7)); }
  });
  return { patch: p, msg: msgs.join(' · ') };
}
// Linhas para CSV/XLSX e arquivo nativo do quadro. Cartões ligados viram soltos com o conteúdo atual.
export function boardRows(b, maps, F) {
  const out = []; b.sections.forEach((s) => cardsOf(b, s.id, { showArchived: true }).forEach((c) => { const v = cardView(c, maps, F); if (v.hidden) return;
    out.push([s.name, v.text, v.owner, v.start, v.due, v.progress, v.priority ? v.priority.toUpperCase() : '', v.checklist.filter((x) => x.done).length + '/' + v.checklist.length, v.archived ? 'Sim' : 'Não', v.linked ? v.mapTitle : '', (v.tags || []).join(', '), (v.note || '').replace(/\n/g, ' ')]); }));
  return { header: ['Coluna', 'Título', 'Responsável', 'Início', 'Prazo', 'Progresso (%)', 'Prioridade', 'Checklist', 'Arquivado', 'Mapa de origem', 'Tags', 'Nota'], rows: out };
}
export function boardCsv(b, maps, F) {
  const { header, rows } = boardRows(b, maps, F); const q = (x) => { const s = String(x == null ? '' : x); return /[",;\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
  return '\ufeff' + [header, ...rows].map((r) => r.map(q).join(';')).join('\r\n');
}
export function boardJson(b, maps, F) {
  const cards = []; b.sections.forEach((s) => cardsOf(b, s.id, { showArchived: true }).forEach((c) => { const v = cardView(c, maps, F); if (v.hidden) return;
    cards.push({ key: c.id, relations: (c.relations || []).map((r) => ({ type: r.type, key: r.cardId })), section: s.id, order: c.order, archived: !!c.archived, tags: c.tags || [], own: { text: v.text, note: v.note, owner: v.owner, due: v.due, start: v.start, priority: v.priority, progress: v.progress, progressManual: !!v.progressManual, prevProgress: v.prevProgress, checklist: v.checklist.map((x) => ({ text: x.text, done: !!x.done })), subtasks: (v.subtasks || []).map((x) => ({ text: x.text, done: !!x.done, owner: x.owner || '', due: x.due || '' })), comments: (v.comments || []).map((x) => ({ by: x.by, text: x.text, at: x.at })), time: v.time ? { total: timeTotal(v.time) } : null } }); }));
  return JSON.stringify({ format: 'ramifica-board', version: 1, title: b.title, ...camposDoVisual(b), tags: b.tags || [], sections: b.sections.map((s) => ({ id: s.id, name: s.name, color: s.color, limit: s.limit, doneAt100: !!s.doneAt100, collapsed: !!s.collapsed, autos: s.autos || [] })), cards }, null, 2);
}
const objeto = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const texto = (v) => typeof v === 'string';
const booleano = (v) => typeof v === 'boolean';
const numero = Number.isFinite;
const idDeArquivo = (v) => (texto(v) && v.length > 0) || numero(v);
const campo = (v, confere) => v == null || confere(v);
const listaDe = (confere) => (v) => Array.isArray(v) && v.every(confere);
const campos = (v, regras) => objeto(v) && Object.entries(regras).every(([k, confere]) => campo(v[k], confere));
const tiposDeRelacao = ['blocks', 'blockedBy', 'related'];

const itemDaLista = (v) => campos(v, { text: texto, done: booleano });
const subtarefa = (v) => itemDaLista(v) && campos(v, { owner: texto, due: texto });
const comentario = (v) => campos(v, { by: texto, text: texto, at: (t) => numero(t) || texto(t) });
const propriamente = (v) => campos(v, {
  text: texto, note: texto, owner: texto, due: texto, start: texto, priority: texto,
  progress: numero, progressManual: booleano, prevProgress: numero,
  checklist: listaDe(itemDaLista), subtasks: listaDe(subtarefa), comments: listaDe(comentario),
  time: (t) => campos(t, { total: numero }), watchers: listaDe(texto),
});
const regraDaColuna = (v) => objeto(v) && ['done', 'owner', 'due'].includes(v.type) &&
  campo(v.value, v.type === 'due' ? (x) => numero(x) || (texto(x) && Number.isFinite(Number(x))) : texto);
const secaoDoArquivo = (v) => campos(v, {
  name: texto, color: texto, limit: numero, doneAt100: booleano, collapsed: booleano, autos: listaDe(regraDaColuna),
}) && idDeArquivo(v.id);
const relacaoDoArquivo = (v) => objeto(v) && tiposDeRelacao.includes(v.type) && idDeArquivo(v.key);
const cartaoDoArquivo = (v) => campos(v, {
  key: idDeArquivo, order: numero, archived: booleano, tags: listaDe(texto),
  relations: listaDe(relacaoDoArquivo), own: propriamente,
}) && idDeArquivo(v.section);

function conteudoDoCartao(own, uid) {
  const conteudo = emptyOwn();
  for (const k of OWN_KEYS) if (own[k] != null) conteudo[k] = own[k];
  return {
    ...conteudo,
    checklist: conteudo.checklist.map((x) => ({ id: uid('ck'), text: x.text || '', done: !!x.done })),
    subtasks: conteudo.subtasks.map((x) => ({ id: uid('st'), text: x.text || '', done: !!x.done, owner: x.owner || '', due: x.due || '' })),
    comments: conteudo.comments.map((x) => ({ id: uid('c'), by: x.by || '', text: x.text || '', at: x.at || Date.now() })),
    time: conteudo.time?.total > 0 ? { total: conteudo.time.total, runStart: null, runBy: null, log: [] } : null,
  };
}

export function boardFromJson(p, uid, by, folder) {
  if (!objeto(p) || p.format !== 'ramifica-board' || (p.version != null && p.version !== 1) ||
      !campos(p, { title: texto, tags: listaDe(texto), cards: listaDe(cartaoDoArquivo), visualNome: texto, visual: (v) => texto(v) || objeto(v) }) ||
      !Array.isArray(p.sections) || !p.sections.length || !p.sections.every(secaoDoArquivo)) return null;
  const secoesDoArquivo = new Set(p.sections.map((s) => String(s.id)));
  if (secoesDoArquivo.size !== p.sections.length || (p.cards || []).some((c) => !secoesDoArquivo.has(String(c.section)))) return null;

  const idm = new Map();
  const sections = p.sections.map((s) => {
    const id = uid('sc');
    idm.set(String(s.id), id);
    return { id, name: s.name || 'Coluna', color: corSegura(s.color) ? s.color : COL_COLORS[0],
      limit: s.limit == null ? null : Math.max(0, s.limit), doneAt100: !!s.doneAt100,
      collapsed: !!s.collapsed, autos: (s.autos || []).slice(0, 3).map(({ type, value }) => ({ type, value })) };
  });
  const km = new Map();
  for (const c of p.cards || []) {
    if (c.key == null) continue;
    const chave = String(c.key);
    if (km.has(chave)) return null;
    km.set(chave, uid('cd'));
  }
  const cards = (p.cards || []).map((c, i) => ({
    id: c.key == null ? uid('cd') : km.get(String(c.key)),
    relations: (c.relations || []).filter((r) => km.has(String(r.key))).map((r) => ({ type: r.type, cardId: km.get(String(r.key)) })),
    section: idm.get(String(c.section)), order: c.order ?? i, archived: !!c.archived,
    tags: c.tags || [], ref: null, own: conteudoDoCartao(c.own || {}, uid), createdAt: Date.now(), by: by || '',
  }));
  return { id: uid('bd'), kind: 'board', title: p.title || 'Quadro importado', ...camposDoVisual(p), author: by || '', folder: folder || null,
    tags: p.tags || [], sections, cards, defaultFor: [], share: { link: false, people: [] }, updatedAt: Date.now(), deletedAt: null };
}

export function setCardTags(b, cardId, tags) { const clean = [...new Set((tags || []).map((t) => String(t).trim().toLowerCase()).filter(Boolean))].slice(0, 10); return { ...b, cards: b.cards.map((c) => (c.id === cardId ? { ...c, tags: clean } : c)) }; }
export function boardTags(b) { return [...new Set((b.cards || []).flatMap((c) => c.tags || []))].sort(); }

export function logCard(b, cardId, by, text) { return { ...b, cards: b.cards.map((c) => (c.id === cardId ? { ...c, activity: [{ by: by || 'Alguém', text, at: Date.now() }, ...(c.activity || [])].slice(0, 50) } : c)) }; }
export const REL_TYPES = { blocks: 'Bloqueia', blockedBy: 'Bloqueada por', related: 'Relacionada a' };
const REL_INV = { blocks: 'blockedBy', blockedBy: 'blocks', related: 'related' };
export function addRelation(b, aId, type, bId) {
  if (!REL_INV[type] || aId === bId) return b;
  const put = (c, t, other) => ({ ...c, relations: [...(c.relations || []).filter((r) => r.cardId !== other), { type: t, cardId: other }] });
  return { ...b, cards: b.cards.map((c) => (c.id === aId ? put(c, type, bId) : c.id === bId ? put(c, REL_INV[type], aId) : c)) };
}
export function removeRelation(b, aId, bId) { return { ...b, cards: b.cards.map((c) => (c.id === aId || c.id === bId ? { ...c, relations: (c.relations || []).filter((r) => r.cardId !== (c.id === aId ? bId : aId)) } : c)) }; }
export function timeTotal(time, now = Date.now()) { if (!time) return 0; return (time.total || 0) + (time.runStart ? now - time.runStart : 0); }
export function fmtDur(ms) { const s = Math.floor(ms / 1000); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60; return (h ? h + ':' + String(m).padStart(2, '0') : String(m)) + ':' + String(x).padStart(2, '0'); }
