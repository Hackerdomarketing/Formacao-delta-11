// Os quadros no navegador: a leitura e a gravação pela Guarda (a mesma dos mapas), o que a tela `quadro` e os ganchos
// `quadros` e `acoes-do-quadro` repartem, e as contas puras da ligação entre o cartão e a ideia.
// Um quadro é uma linha de `mapas` (o dado é o JSON do protótipo, `kind: 'board'`); a Guarda não sabe a diferença: a versão
// lida, o choque e a "(cópia deste aparelho)" são os do mapa. Só o dono vê: a Guarda lê só os mapas da própria conta.
import { addCard, emptyOwn, makeBoard } from './boards.js';
import * as F from './features.js';
import { camposDoVisual } from './visual-guardado.js';

const CHAVES_DA_TAREFA = ['owner', 'due', 'start', 'priority', 'progress', 'progressManual', 'prevProgress', 'checklist', 'subtasks', 'time', 'watchers'];

export function uid(prefixo) {
  try { if (typeof crypto !== 'undefined' && crypto.randomUUID && prefixo === 'bd') return crypto.randomUUID(); } catch (e) { /* cai no sorteio */ }
  return prefixo + '_' + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
}

/** O que a tela e os ganchos repartem. `estado`: vazio, carregando, pronta ou falha. */
export const loja = { estado: 'vazio', erro: null, G: null, quadros: [], mapas: [], versoes: {}, pedido: null, carregando: null, v: 0 };
const ouvintes = new Set();
export function aoMudar(fn) { ouvintes.add(fn); return () => { ouvintes.delete(fn); }; }
function avisar() { loja.v++; for (const o of [...ouvintes]) { try { o(loja.v); } catch (e) { /* um ouvinte não derruba os outros */ } } }

/** Quem abre a tela `quadro` diz qual quadro (e qual cartão) antes de `apoio.ir('quadro')`; `irTela` do `index.html` não leva opções. */
export function pedirAbertura(id, cartao) { loja.pedido = { id: String(id), cartao: cartao || null }; }
export function aberturaPedida() { return loja.pedido; }

export function normalizarQuadro(m, id, titulo) {
  const secoes = Array.isArray(m.sections) ? m.sections : [];
  return { ...m, id, kind: 'board', title: titulo != null ? titulo : m.title || '', sections: secoes, cards: Array.isArray(m.cards) ? m.cards : [], tags: Array.isArray(m.tags) ? m.tags : [], deletedAt: m.deletedAt || null };
}

/** Separa o que a Guarda trouxe: os quadros (kind board) e os mapas (para os cartões ligados). */
export function separar(linhas) {
  const quadros = []; const mapas = []; const versoes = {};
  for (const x of Array.isArray(linhas) ? linhas : []) {
    const m = x && x.mapa && typeof x.mapa === 'object' ? x.mapa : null; if (!m) continue;
    versoes[x.id] = x.versaoLida || 0;
    if (m.kind === 'board') {
      const t = x.titulo != null && x.titulo !== '' ? x.titulo : m.title || '';
      quadros.push({ id: x.id, titulo: t, board: normalizarQuadro(m, x.id, t), naLixeira: !!x.naLixeira || !!m.deletedAt });
    } else if (m.nodes && m.rootId && m.nodes[m.rootId]) {
      mapas.push(F.migrateMapTasks({ ...m, id: x.id, title: x.titulo != null ? x.titulo : m.title, deletedAt: x.naLixeira ? m.deletedAt || Date.now() : null }));
    }
  }
  return { quadros, mapas, versoes };
}

const guardaDe = (apoio) => { try { return (apoio && apoio.ramifica && apoio.ramifica.guarda && apoio.ramifica.guarda()) || null; } catch (e) { return null; } };

/** A Guarda não entrega leitura velha: enquanto há gravação no meio, pede de novo com folga. `segue` diz se ainda interessa. */
export async function lerDaGuarda(G, segue = () => true) {
  for (let n = 0; ; n++) {
    let r; try { r = await G.entrar(); } catch (e) { r = { ok: false, erro: 'sem-rede' }; }
    if (!r || r.ok || r.mensagem !== 'leitura velha' || !segue()) return r;
    await new Promise((f) => setTimeout(f, Math.min(8000, 500 * 2 ** n)));
  }
}

/** Lê tudo pela Guarda. `forcar` lê de novo (depois de um choque). Nunca lança. */
export function carregar(apoio, forcar) {
  const G = guardaDe(apoio);
  if (!G) { loja.estado = 'falha'; loja.erro = 'sem-rede'; avisar(); return Promise.resolve({ ok: false, erro: 'sem-rede' }); }
  if (loja.G && loja.G !== G) { loja.quadros = []; loja.mapas = []; loja.versoes = {}; loja.estado = 'vazio'; loja.pedido = null; }
  if (loja.estado === 'pronta' && loja.G === G && !forcar) return Promise.resolve({ ok: true });
  if (loja.carregando && loja.carregando.G === G) return loja.carregando.p;
  if (loja.estado !== 'pronta') { loja.estado = 'carregando'; avisar(); }
  const p = (async () => {
    const r = await lerDaGuarda(G, () => guardaDe(apoio) === G);
    loja.carregando = null;
    if (guardaDe(apoio) !== G) return { ok: false, erro: 'nao-confere' };
    if (!r || !r.ok) { loja.estado = 'falha'; loja.erro = r && r.erro; avisar(); return { ok: false, erro: (r && r.erro) || 'sem-rede' }; }
    const s = separar(r.valor && r.valor.mapas);
    loja.G = G; loja.quadros = s.quadros; loja.mapas = s.mapas; loja.versoes = s.versoes; loja.estado = 'pronta'; loja.erro = null; avisar();
    return { ok: true };
  })();
  loja.carregando = { G, p };
  return p;
}

export const quadroPorId = (id) => loja.quadros.find((q) => q.id === id) || null;
export const quadrosVivos = () => loja.quadros.filter((q) => !q.naLixeira).sort((a, b) => (b.board.updatedAt || 0) - (a.board.updatedAt || 0));

/** Grava o quadro pela Guarda (a versão lida é a da última leitura; a Guarda segue a que ela mesma gravou). */
export function salvarQuadro(apoio, id, board) {
  const b = { ...board, id, kind: 'board', updatedAt: Date.now() };
  const q = quadroPorId(id);
  const item = { id, titulo: b.title || '', board: b, naLixeira: !!b.deletedAt };
  loja.quadros = q ? loja.quadros.map((x) => (x.id === id ? item : x)) : [...loja.quadros, item];
  const G = guardaDe(apoio);
  if (G && typeof G.mudou === 'function') G.mudou({ id, titulo: b.title || '', mapa: b, versaoLida: loja.versoes[id] || 0, naLixeira: !!b.deletedAt });
  avisar();
  return b;
}

/** Grava um mapa que mudou por causa de um cartão ligado (a tarefa da ideia é do mapa). */
export function salvarMapa(apoio, mapa) {
  const m = { ...mapa, updatedAt: Date.now() };
  loja.mapas = loja.mapas.map((x) => (x.id === m.id ? m : x));
  if (apoio && typeof apoio.mapaGravado === 'function') apoio.mapaGravado(m);
  const G = guardaDe(apoio);
  if (G && typeof G.mudou === 'function') {
    const vs = m.versions || [];
    G.mudou({ id: m.id, titulo: m.title || '', mapa: vs.length > 15 ? { ...m, versions: vs.slice(-15) } : m, versaoLida: loja.versoes[m.id] || 0, naLixeira: !!m.deletedAt });
  }
  avisar();
  return m;
}

export function criarQuadro(apoio, modelo, { titulo, pasta, autor } = {}) {
  const b = makeBoard(modelo || 'kanban', uid, autor || '', pasta || null, titulo);
  return salvarQuadro(apoio, b.id, b);
}

/** Duplica: os cartões ligados viram soltos, com o conteúdo de agora. */
export function duplicarQuadro(apoio, id, autor) {
  const q = quadroPorId(id); if (!q) return null;
  const b = q.board; const ids = {}; const secoes = b.sections.map((s) => { const n = uid('sc'); ids[s.id] = n; return { ...s, id: n }; });
  const cards = (b.cards || []).map((c) => {
    const v = visaoDoCartao(c, loja.mapas);
    return { id: uid('cd'), section: ids[c.section] || secoes[0].id, order: c.order || 0, archived: !!c.archived, tags: c.tags || [], ref: null, relations: [], activity: [], createdAt: Date.now(), by: autor || '',
      own: { ...emptyOwn(v.text), note: v.note, owner: v.owner, due: v.due, start: v.start, priority: v.priority, progress: v.progress, progressManual: v.progressManual, prevProgress: v.prevProgress, checklist: v.checklist, subtasks: v.subtasks, comments: v.comments, time: v.time ? { total: v.time.total || 0, runStart: null, runBy: null, log: [] } : null, watchers: [] } };
  });
  const novo = { ...b, ...camposDoVisual(b), id: uid('bd'), title: (b.title || 'Quadro') + ' (cópia)', author: autor || b.author, sections: secoes, cards, deletedAt: null, updatedAt: Date.now() };
  return salvarQuadro(apoio, novo.id, novo);
}

function visaoDoCartao(c, mapas) {
  // Uma leitura sem a ajuda de `cardView` (que pede as funções de tarefa): o suficiente para duplicar e exportar.
  if (!c.ref) return { ...emptyOwn(), ...(c.own || {}) };
  const m = mapas.find((x) => x.id === c.ref.mapId); const n = m && m.nodes[c.ref.nodeId];
  if (!m || m.deletedAt || !n) return { ...emptyOwn('Origem removida') };
  const t = n.task || {};
  return { ...emptyOwn(n.text), note: n.note || '', owner: t.owner || '', due: t.due || '', start: t.start || '', priority: t.priority || '', progress: t.progress || 0, progressManual: !!t.progressManual, prevProgress: t.prevProgress == null ? null : t.prevProgress,
    checklist: t.checklist || [], subtasks: t.subtasks || [], time: t.time || null, comments: n.comments || [] };
}

/** Aplica no mapa o que mudou num cartão ligado: o texto, a nota e os comentários são da ideia; o resto, da tarefa dela. */
export function aplicarNaIdeia(mapa, nodeId, patch) {
  const n = mapa && mapa.nodes && mapa.nodes[nodeId]; if (!n) return mapa;
  const task = { ...(F.normalizeTask(n.task) || F.normalizeTask({})), on: true }; const nn = { ...n };
  for (const k of Object.keys(patch)) {
    if (k === 'text') nn.text = patch.text; else if (k === 'note') nn.note = patch.note; else if (k === 'comments') nn.comments = patch.comments;
    else if (CHAVES_DA_TAREFA.includes(k)) task[k] = patch[k];
  }
  nn.task = F.normalizeTask(task);
  return { ...mapa, nodes: { ...mapa.nodes, [nodeId]: nn } };
}

/** Põe o cartão ligado a uma ideia no fim da coluna e devolve o quadro e o cartão. */
export function ligarIdeia(board, mapaId, nodeId, secaoId) {
  const secao = (board.sections || []).find((s) => s.id === secaoId) || (board.sections || [])[0]; if (!secao) return { board, card: null };
  const ja = (board.cards || []).find((c) => c.ref && c.ref.mapId === mapaId && c.ref.nodeId === nodeId); if (ja) return { board, card: ja };
  const b = addCard(board, secao.id, { ref: { mapId: mapaId, nodeId } }, uid, '');
  return { board: b, card: b.cards[b.cards.length - 1] };
}

/** O cartão sai do quadro. */
export function tirarCartao(board, cardId) { return { ...board, cards: (board.cards || []).filter((c) => c.id !== cardId) }; }

/** Os quadros que têm cartão ligado à ideia (um só, na regra de hoje). */
export function cartaoDaIdeia(mapaId, nodeId) {
  for (const q of loja.quadros) { if (q.naLixeira) continue; const c = (q.board.cards || []).find((x) => x.ref && x.ref.mapId === mapaId && x.ref.nodeId === nodeId); if (c) return { quadro: q, card: c }; }
  return null;
}

/** Com acesso: o ADM, ou plano e fim de hoje para frente. Sem a resposta, só olhar. */
export async function temAcesso(apoio) {
  try {
    const r = await apoio.ramifica.acesso.meuAcesso();
    if (!r || !r.ok) return false;
    const a = r.valor; if (a.adm) return true;
    if (!a.plano) return false;
    return !a.fim || new Date(a.fim).getTime() >= Date.now();
  } catch (e) { return false; }
}

export async function quemSou(apoio) {
  try { const s = await apoio.ramifica.entrada.sessaoAtual(); return s ? { nome: s.nome || String(s.email || '').split('@')[0], email: s.email || '' } : { nome: '', email: '' }; } catch (e) { return { nome: '', email: '' }; }
}
