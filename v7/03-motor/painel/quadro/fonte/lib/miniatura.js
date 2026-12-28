// A miniatura do cartão da lista (lista.md, "A miniatura do cartão"): o próprio mapa, no estilo e no formato guardados.
// Puro, sem React nem DOM: lê o que a Guarda já traz de cada mapa (ideias, central, formato e `visual`) e devolve
// o fundo (CSS) e uma imagem SVG sem texto. As cores vêm do estilo (styles.js); a única escrita aqui é o contorno `#2a2a2a` da ideia central oval, o mesmo que `nodeBox` usa para ela.
import { computeLayout } from './layout.js';
import { corDaColuna, estiloDaColuna, estiloDoQuadro } from './estilo-quadro.js';
import { bgStyle, branchColor, edgeStroke, edgeWidth, readableText, reshape, resolveStyle } from './styles.js';

export const ALTURA = 118; // a altura do alto do cartão, em px
export const LARGURA = 250; // a largura de referência do desenho (a menor coluna da grade)
export const FOLGA = 12; // a folga de cada lado
export const ESCALA_MAXIMA = 0.5; // nunca passa da metade do tamanho real
const NIVEIS = 2; // a ideia central e os níveis 1 e 2

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
const num = (n) => Math.round(n * 100) / 100;

// As ideias à vista no mapa (as escondidas por uma ideia recolhida ficam fora), só até o nível 2.
export function ideiasDaMiniatura(m) {
  const nodes = m.nodes || {};
  const filhos = {};
  for (const id in nodes) {
    const n = nodes[id];
    if (n.parentId == null || !nodes[n.parentId]) continue;
    (filhos[n.parentId] ||= []).push(n);
  }
  for (const k in filhos) filhos[k].sort((a, b) => a.order - b.order);
  const vis = {};
  const andar = (id, nivel) => {
    vis[id] = nodes[id];
    if (nivel >= NIVEIS) return;
    if (nodes[id].collapsed && nodes[id].parentId != null) return;
    (filhos[id] || []).forEach((f) => andar(f.id, nivel + 1));
  };
  if (nodes[m.rootId]) andar(m.rootId, 0);
  return vis;
}

function fundoDoEstilo(S) {
  const f = bgStyle(S);
  let tamanho = 'auto';
  if (f.fixed) tamanho = f.sizes || `${f.size}px ${f.size}px`;
  else if (f.sizes) tamanho = f.sizes.split(',').map((p) => p.trim().split(' ').map((v) => `${num(parseFloat(v) * ESCALA_MAXIMA)}px`).join(' ')).join(', ');
  else if (f.size) tamanho = `${num(f.size * ESCALA_MAXIMA)}px ${num(f.size * ESCALA_MAXIMA)}px`;
  return { backgroundColor: f.backgroundColor, backgroundImage: f.backgroundImage, backgroundSize: tamanho };
}

function risco(x, y, w, h, cor, esp) {
  const rw = (w * 2) / 3;
  const rh = Math.min(esp, h / 2.5);
  return `<rect x="${num(x + (w - rw) / 2)}" y="${num(y + (h - rh) / 2)}" width="${num(rw)}" height="${num(rh)}" rx="${num(rh / 2)}" fill="${esc(cor)}"/>`;
}

function caixa(S, p, i, k, esp) {
  const b = S.box;
  const bc = branchColor(S, i);
  const cor = b.bgColor === 'branch' ? bc : b.bgColor;
  const borda = b.borderColor === 'branch' ? bc : b.borderColor;
  const { x, y, w, h } = p;
  const fio = Math.max(b.border || 0, 1 / k);
  const raio = typeof b.radius === 'number' ? Math.min(b.radius, h / 2) : 4;
  switch (b.fill) {
    case 'none':
      return risco(x, y, w, h, S.text.color, esp);
    case 'underline': {
      const linha = S.line.mode === 'branch' ? bc : S.text.color;
      return `<line x1="${num(x)}" y1="${num(y + h)}" x2="${num(x + w)}" y2="${num(y + h)}" stroke="${esc(linha)}" stroke-width="${num(Math.max(1.2, 1 / k))}"/>${risco(x, y, w, h, S.text.color, esp)}`;
    }
    case 'highlight':
      return `<rect x="${num(x)}" y="${num(y + h * 0.2)}" width="${num(w)}" height="${num(h * 0.6)}" fill="${esc(bc)}" opacity=".55"/>${risco(x, y, w, h, S.text.color, esp)}`;
    case 'watercolor':
      return `<ellipse cx="${num(x + w / 2)}" cy="${num(y + h / 2)}" rx="${num(w / 2 + 6)}" ry="${num(h / 2 + 4)}" fill="${esc(bc)}" opacity=".6"/>${risco(x, y, w, h, S.text.color, esp)}`;
    default: {
      const enche = b.fill === 'outline' ? S.bg.color : cor;
      const sombra = b.shadow === 'hard' ? `<rect x="${num(x + 4)}" y="${num(y + 4)}" width="${num(w)}" height="${num(h)}" rx="${num(raio)}" fill="${esc(borda)}"/>` : '';
      const traco = b.border ? ` stroke="${esc(borda)}" stroke-width="${num(fio)}"` : '';
      const letra = b.fill === 'outline' ? S.text.color : readableText(enche, S.text.color, S.ui.dark);
      return `${sombra}<rect x="${num(x)}" y="${num(y)}" width="${num(w)}" height="${num(h)}" rx="${num(raio)}" fill="${esc(enche)}"${traco}/>${risco(x, y, w, h, letra, esp)}`;
    }
  }
}

function central(S, p, k, esp) {
  const { x, y, w, h } = p;
  const r = S.root;
  const cheio = r.bg === 'transparent' ? S.text.color : r.bg;
  switch (r.shape) {
    case 'none':
      return `${risco(x, y, w, h, r.fg, esp)}<line x1="${num(x)}" y1="${num(y + h)}" x2="${num(x + w)}" y2="${num(y + h)}" stroke="${esc(r.fg)}" stroke-width="${num(Math.max(2, 1.5 / k))}" stroke-linecap="round"/>`;
    case 'circle':
      return `<ellipse cx="${num(x + w / 2)}" cy="${num(y + h / 2)}" rx="${num(w / 2)}" ry="${num(h / 2)}" fill="none" stroke="${esc(S.ui.sel)}" stroke-width="${num(Math.max(2, 1.5 / k))}"/>${risco(x, y, w, h, r.fg, esp)}`;
    case 'oval':
      return `<ellipse cx="${num(x + w / 2)}" cy="${num(y + h / 2)}" rx="${num(w / 2)}" ry="${num(h / 2)}" fill="${esc(cheio)}" stroke="#2a2a2a" stroke-width="${num(Math.max(2, 1 / k))}"/>${risco(x, y, w, h, r.fg, esp)}`;
    default: {
      const raio = r.shape === 'pill' ? h / 2 : Math.min(typeof r.radius === 'number' ? r.radius : 10, h / 2);
      return `<rect x="${num(x)}" y="${num(y)}" width="${num(w)}" height="${num(h)}" rx="${num(raio)}" fill="${esc(cheio)}"/>${risco(x, y, w, h, readableText(cheio, r.fg, S.ui.dark), esp)}`;
    }
  }
}

function desenhar(m, S) {
  const vis = ideiasDaMiniatura(m);
  const lo = m.layoutOpts || {};
  const offsets = Object.fromEntries(Object.entries(m.offsets || {}).filter(([id]) => vis[id]));
  const ancora = S.box.fill === 'underline' || S.box.fill === 'none' ? 16 : 0;
  const lay = computeLayout(vis, m.rootId, {}, m.style || 'radial', { spaceV: lo.spaceV ?? 1, spaceH: lo.spaceH ?? 1, widths: {}, offsets, snap: lo.snap !== false, textAnchor: ancora });
  const b = lay.bounds;
  const k = Math.min(ESCALA_MAXIMA, (LARGURA - 2 * FOLGA) / Math.max(b.w, 1), (ALTURA - 2 * FOLGA) / Math.max(b.h, 1));
  const tx = LARGURA / 2 - (b.x + b.w / 2) * k;
  const ty = ALTURA / 2 - (b.y + b.h / 2) * k;
  const esp = Math.max(6, 2.5 / k);
  const linhas = lay.edges.filter((e) => lay.pos[e.id]).map((e) => {
    const q = lay.pos[e.id];
    const w = Math.max(1, edgeWidth(S, q.depth) * k) / k;
    const traco = edgeStroke(S, q.branch, q.depth, null);
    const d = reshape(e.d, S.line.shape, e.id);
    if (S.line.shape === 'quill') return `<path d="${esc(d)}" fill="${esc(traco)}" stroke="none"/>`;
    const tracejada = S.line.dash ? ` stroke-dasharray="${num(w * 4)} ${num(w * 3)}"` : '';
    return `<path d="${esc(d)}" fill="none" stroke="${esc(traco)}" stroke-width="${num(w)}" stroke-linecap="round"${tracejada}/>`;
  });
  const ids = Object.keys(lay.pos).filter((id) => id !== '__ghost' && id !== m.rootId).sort((a, c) => lay.pos[a].depth - lay.pos[c].depth);
  const caixas = ids.map((id) => caixa(S, lay.pos[id], lay.pos[id].branch, k, esp));
  const raiz = lay.pos[m.rootId] ? central(S, lay.pos[m.rootId], k, esp) : '';
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${LARGURA} ${ALTURA}" width="${LARGURA}" height="${ALTURA}"><g transform="translate(${num(tx)} ${num(ty)}) scale(${Math.round(k * 10000) / 10000})">${linhas.join('')}${caixas.join('')}${raiz}</g></svg>`;
  return { svg, escala: k, caixa: { x: b.x * k + tx, y: b.y * k + ty, w: b.w * k, h: b.h * k } };
}

export const urlDaImagem = (svg) => `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg).replace(/'/g, '%27').replace(/\(/g, '%28').replace(/\)/g, '%29')}`;

// A miniatura de um mapa: { fundo, svg, url, escala, caixa }. `fundo` é o CSS do fundo do estilo.
// Sem `visual`, o estilo é o Grafite (resolveStyle). Sem ideia central, só o fundo.
const guardadas = new WeakMap();
export function miniatura(m) {
  const S = resolveStyle(m);
  const chave = JSON.stringify([m.style || 'radial', m.visual || null, m.theme || null, m.layoutOpts || null, m.offsets || null, m.rootId]);
  const g = m.nodes && guardadas.get(m.nodes);
  if (g && g.chave === chave) return g.valor;
  const fundo = fundoDoEstilo(S);
  let valor;
  if (!m.nodes || !m.nodes[m.rootId]) valor = { fundo, svg: '', url: '', escala: 0, caixa: null };
  else {
    const d = desenhar(m, S);
    valor = { fundo, svg: d.svg, url: urlDaImagem(d.svg), escala: d.escala, caixa: d.caixa };
  }
  if (m.nodes) guardadas.set(m.nodes, { chave, valor });
  return valor;
}

// Na lista e na Lixeira, conta os cartões do quadro, com as colunas apoiadas embaixo. Na escolha de estilos (`previa`), um quadro
// pequeno: colunas alinhadas em cima, na largura toda, com a faixa, o nome e os cartões.
export function miniaturaQuadro(h, b, previa = false) {
  const secs = (b.sections || []).slice(0, previa ? 3 : 6);
  const quantos = secs.map((sc) => (b.cards || []).filter((c) => c.section === sc.id && !c.archived).length);
  const max = Math.max(1, ...quantos);
  const cores = (b.sections || []).map((sc) => sc.color);
  const cartao = (altura, key) => h('b', {
    key, style: {
      display: 'block', position: 'relative', height: altura, flexShrink: 0, boxSizing: 'border-box', borderRadius: 3,
      background: 'var(--q-mini-imagem), var(--q-cartao)', border: 'var(--q-mini-borda)', boxShadow: 'var(--q-mini-sombra)',
    },
  }, altura >= 9 ? marca(altura > 11 ? 3.5 : 1.5) : null, altura >= 9 ? risco('55%', altura > 11 ? 5 : 3, 'var(--q-titulo)') : null);
  const risco = (width, top, background) => h('i', { key: 'r', style: { position: 'absolute', left: 4, top, width, height: 2, borderRadius: 1, background, opacity: 0.75 } });
  // o marca-texto do estilo, atrás do risco que faz as vezes do título
  const marca = (top) => h('i', { key: 'm', style: { position: 'absolute', left: 2.5, top, width: 'calc(55% + 3px)', height: 5, borderRadius: 1, background: 'var(--q-mini-marca)' } });
  // Na prévia, o pé do cabeçalho do estilo a 40%: a divisória, o desenho dele (régua, traço, rabisco) e o canto de caneta do Caderno,
  // que vem nas camadas `antes` e `depois`.
  // No cabeçalho em bloco as camadas ficam de fora: o recorte do bloco deixaria só um caco do contorno solto (Sketchnote).
  const camadaDoCab = (k) => h('i', { key: k, style: {
    position: 'absolute', inset: `var(--q-cab-${k}-margem)`, width: `var(--q-cab-${k}-largura)`, height: `var(--q-cab-${k}-altura)`, background: `var(--q-cab-${k}-fundo)`,
    border: `var(--q-cab-${k}-borda)`, borderRadius: `var(--q-cab-${k}-raio)`, boxSizing: 'content-box',
  } });
  // O desenho de largura fixa (o tracejado do Quadro negro) não encolhe: aparece um pedaço dele, na largura dos cartões, com uns cinco traços.
  // A pincelada solta do fundo (Aquarela) desce para o vão, senão passa por trás do nome.
  const FIXO = /\/\d+px \d+px no-repeat/;
  const peDoCab = (v) => {
    const imagem = v['--q-cab-imagem'] || 'none';
    const fixo = FIXO.test(imagem);
    const solta = parseFloat(String(v['--q-cab-depois-margem']).split(' ')[2]) > 0 && v['--q-cab-depois-fundo'] !== 'none';
    return [h('i', { key: 's', style: {
      position: 'absolute', left: 0, bottom: solta ? -2 : 0, width: '250%', height: 20, transform: 'scale(.4)', transformOrigin: '0 100%',
      background: `var(--q-cab-linha) center bottom/calc(100% - 2*var(--q-cab-linha-margem)) var(--q-cab-linha-altura) no-repeat,${fixo ? 'none' : imagem}`,
    } }, v['--q-cab-margem'] === '0px' ? [camadaDoCab('antes'), camadaDoCab('depois')] : null),
    // 3 px de cada lado, como os cartões; a largura é dividida pela escala para sobrar o espaço certo depois de reduzir
    fixo ? h('i', { key: 'f', style: { position: 'absolute', left: 3, bottom: -0.5, width: 'calc((100% - 6px)/.34)', height: 8, transform: 'scale(.34)', transformOrigin: '0 100%', background: imagem } }) : null];
  };
  const doQuadro = estiloDoQuadro(b.visual);
  // Na prévia, a malha do fundo e o padrão da coluna. A de linhas vai a 40%, como o pé do cabeçalho: no tamanho real só caberiam uns
  // riscos soltos. A de pontinhos fica como é: reduzida, sumiria.
  const malha = (key, imagem, tamanho) => {
    if (!imagem || imagem === 'none') return null;
    const k = /^(repeating-)?linear-gradient/.test(imagem) ? 0.4 : 1;
    return h('i', { key, style: { position: 'absolute', left: 0, top: 0, width: `${100 / k}%`, height: `${100 / k}%`, transform: `scale(${k})`, transformOrigin: '0 0', backgroundImage: imagem, backgroundSize: tamanho } });
  };
  return h('div', {
    'data-miniatura': previa ? undefined : 'quadro', 'data-visual-quadro': 'aplicado', 'aria-hidden': true,
    style: {
      '--q-margem': '9px', ...doQuadro, ...(previa && { backgroundImage: 'none' }), height: previa ? 64 : 118, borderBottom: '1px solid #f4f4f5', borderRadius: previa ? 5 : '12px 12px 0 0',
      overflow: 'hidden', position: 'relative', display: 'flex', justifyContent: 'center', boxSizing: 'border-box',
      alignItems: previa ? 'flex-start' : 'flex-end', gap: previa ? 5 : 8, padding: previa ? '6px 8px 0' : '0 0 22px',
    },
  }, previa ? malha('malha', doQuadro.backgroundImage, doQuadro.backgroundSize) : null, secs.map((sc, i) => {
    const daColuna = estiloDaColuna(b.visual, i, cores);
    const v = { ...doQuadro, ...daColuna };
    // Um fio a 5 px ou mais do pé (o ciano do Vaporwave) chega, reduzido, à altura do risco do nome: ali o risco sobe 1 px.
    const fioAlto = [...String(v['--q-cab-imagem']).matchAll(/bottom (\d+)px/g)].some((f) => Number(f[1]) >= 5);
    return h('span', {
    key: sc.id, style: previa
      ? { ...daColuna, position: 'relative', flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 3, paddingBottom: 3, background: 'var(--q-coluna)', borderRadius: 4, boxShadow: 'var(--q-mini-coluna)', overflow: 'hidden' }
      : { ...daColuna, width: 26, display: 'flex', flexDirection: 'column', gap: 4 },
  }, previa ? malha('padrao', v['--q-coluna-padrao'], v['--q-coluna-tamanho']) : null,
  h('i', { style: { ...(previa && { position: 'relative' }), display: 'block', height: previa ? 3 : 4, flexShrink: 0, borderRadius: previa ? 0 : 2, background: corDaColuna(sc.color) } }),
  previa ? h('span', { style: { position: 'relative', display: 'block', height: 8, margin: '-3px 0 0', flexShrink: 0, background: 'var(--q-cab-tinta)' } }, peDoCab(v), risco('45%', fioAlto ? 2 : 3, 'var(--q-cab-texto)')) : null,
  previa ? h('span', { style: { display: 'flex', flexDirection: 'column', gap: 3, padding: '0 3px' } }, Array.from({ length: quantos[i] }, (_, k) => cartao(k === 1 && i === 0 ? 13 : 9, k)))
    : cartao(Math.round(8 + (46 * quantos[i]) / max), 'c'));
  }));
}
