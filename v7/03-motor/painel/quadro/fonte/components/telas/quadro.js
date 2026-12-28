// Tela `quadro` (as tarefas em colunas; Camada 5). Página: .delta-11/experiencia/telas/quadro.md.
// Amostra: .delta-11/luz/amostras/camada-5/mapa/quadro.html (a aparência vem de quadro.css, tirada dela).
// O quadro é uma linha de `mapas` (kind board) e grava pela mesma Guarda dos mapas (lib/quadro-dados.js). Só o dono o vê: a Guarda
// lê só os mapas da própria conta, e um endereço de quadro que não é dela cai em "Este quadro não existe nesta conta.".
// apoio = { ramifica, ir(tela, opcoes), aviso(texto) }, como nas outras telas. JS puro com React.createElement.
// Qual quadro abrir: quem navega chama `pedirAbertura(id, cartao)` (lib/quadro-dados.js) antes de `apoio.ir('quadro')`.
import { pecasDoEditor } from '../pecas/editor.js';
import {
  addCard, addRelation, addSection, archiveCard, boardCsv, boardJson, boardRows, cardView, cardsOf, chkProgress, COL_COLORS, deleteCard, deleteSection,
  fmtDur, logCard, moveCard, moveSection, overLimit, REL_TYPES, removeRelation, runAutos, setCardTags, boardTags, timeTotal, updateCardOwn, updateSection, emptyOwn,
} from '../../lib/boards.js';
import { criarPainelDoQuadro } from './estilos-do-quadro.js';
import { corDaColuna, estiloDaColuna, estiloDoQuadro, nomeDoEstiloDoQuadro } from '../../lib/estilo-quadro.js';
import { mudarVisualDoQuadro } from '../../lib/visual-guardado.js';
import { eCelular, vigiarCelular } from '../../lib/celular.js';
import { tableXlsx } from '../../lib/exportDocs.js';
import * as F from '../../lib/features.js';
import { aberturaPedida, aoMudar, aplicarNaIdeia, carregar, loja, quadroPorId, quemSou, salvarMapa, salvarQuadro, tirarCartao, uid } from '../../lib/quadro-dados.js';

export const ligada = true;
/** `true` quando o endereço abre a tela (`/quadro`), mesmo sem sessão: o `index.html` olha o caminho ao abrir. */
export const porEndereco = false;

const CAMINHOS = {
  voltar: ['M19 12H5', 'm12 19-7-7 7-7'], nuvem: ['m2 2 20 20', 'M5.782 5.782A7 7 0 0 0 9 19h8.5a4.5 4.5 0 0 0 1.307-.193', 'M21.532 16.5A4.5 4.5 0 0 0 17.5 10h-1.79A7.008 7.008 0 0 0 10 5.07'],
  olho: ['M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z', 'M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0'], visto: ['M20 6 9 17l-5-5'], fechar: ['M18 6 6 18', 'm6 6 12 12'],
  nota: ['M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z', 'M14 2v5h5', 'M9 13h6', 'M9 17h4'], pessoaUma: ['M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0', 'M4 21a8 8 0 0 1 16 0'],
  relogio: ['M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0', 'M12 7v5l3 2'], cadeado: ['M6 11h12a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1Z', 'M8 11V7a4 4 0 0 1 8 0v4'],
  itens: ['m3 6 2 2 3-4', 'm3 17 2 2 3-4', 'M12 6h9', 'M12 18h9'], ramo: ['M6 3v12a3 3 0 0 0 3 3h6', 'M6 8h9', 'M21 8a3 3 0 1 1-6 0 3 3 0 0 1 6 0', 'M21 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0'],
  mapa: ['M3 9h7v6H3Z', 'M10 12h4', 'M21 4h-4a3 3 0 0 0-3 3v10a3 3 0 0 0 3 3h4'], cronometro: ['M20 14a8 8 0 1 1-16 0 8 8 0 0 1 16 0', 'M12 10v4', 'M9 2h6'],
  alerta: ['M12 3 2 20.5h20Z', 'M12 10v4', 'M12 17.2v.1'], caixa: ['M3 4h18v5H3Z', 'M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9', 'M10 13h4'],
};
const PRIORIDADES = { p1: ['Prioridade alta', 'Alta'], p2: ['Prioridade média', 'Média'], p3: ['Prioridade baixa', 'Baixa'] };

const plural = (n, um, varios) => n + ' ' + (n === 1 ? um : varios);
const curto = (d) => (d && /^\d{4}-\d{2}-\d{2}/.test(d) ? d.slice(8, 10) + '/' + d.slice(5, 7) : d || '');
const iniciais = (nome) => String(nome || '').trim().split(/\s+/).slice(0, 2).map((p) => p.charAt(0).toUpperCase()).join('') || '?';
function quando(v) {
  const t = Number(v); if (!Number.isFinite(t) || !t) return '';
  const d = (Date.now() - t) / 60000;
  if (d < 1) return 'agora mesmo'; if (d < 60) return 'há ' + Math.floor(d) + ' min'; if (d < 1440) return 'há ' + Math.floor(d / 60) + ' h';
  return new Date(t).toLocaleDateString('pt-BR', { day: 'numeric', month: 'short' });
}
const hora = (d) => d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });

let cssPronto = false;
let cargaCss;
function carregarCss() {
  if (cargaCss) return cargaCss;
  cargaCss = new Promise((resolver) => {
    const folha = document.createElement('link');
    folha.id = 'quadro-css';
    folha.rel = 'stylesheet';
    folha.href = new URL('./quadro.css', import.meta.url).href;
    folha.addEventListener('load', () => {
      cssPronto = true;
      resolver('pronto');
    }, { once: true });
    folha.addEventListener('error', () => {
      folha.remove();
      cargaCss = undefined;
      resolver('falha');
    }, { once: true });
    document.head.appendChild(folha);
  });
  return cargaCss;
}

export function criar(React, apoio) {
  const { Selecao, Marcar, Data, Deslizante, Sugestoes } = pecasDoEditor(React);
  const h = React.createElement;
  const { useState, useEffect, useLayoutEffect, useRef, useReducer } = React;
  const Ic = (nome, tam = 16, estilo) => h('svg', { className: 'ic', width: tam, height: tam, viewBox: '0 0 24 24', 'aria-hidden': true, style: estilo }, CAMINHOS[nome].map((d, i) => h('path', { key: i, d })));
  const Mais3 = () => h('svg', { width: 16, height: 16, viewBox: '0 0 24 24', 'aria-hidden': true, style: { fill: 'currentColor', display: 'block' } }, h('circle', { cx: 5, cy: 12, r: 1.7 }), h('circle', { cx: 12, cy: 12, r: 1.7 }), h('circle', { cx: 19, cy: 12, r: 1.7 }));
  const IconeEstado = ({ feito, p }) => {
    if (feito) return h('svg', { width: 13, height: 13, viewBox: '0 0 16 16', 'aria-hidden': true }, h('circle', { cx: 8, cy: 8, r: 7, fill: '#2f9e44' }), h('path', { d: 'M5 8.2 7 10.2 11 6', fill: 'none', stroke: '#fff', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round' }));
    const a = (p / 100) * Math.PI * 2; const x = 8 + 5 * Math.sin(a); const y = 8 - 5 * Math.cos(a);
    return h('svg', { width: 13, height: 13, viewBox: '0 0 16 16', 'aria-hidden': true }, h('circle', { cx: 8, cy: 8, r: 6.5, fill: 'none', stroke: p > 0 ? '#2f6fdb' : '#a1a1aa', strokeWidth: 1.4 }),
      p > 0 ? (p >= 100 ? h('circle', { cx: 8, cy: 8, r: 5, fill: '#2f6fdb' }) : h('path', { d: 'M8 8 V3 A5 5 0 ' + (p > 50 ? 1 : 0) + ' 1 ' + x.toFixed(2) + ' ' + y.toFixed(2) + ' Z', fill: '#2f6fdb' })) : null);
  };
  const rotuloEstado = (v) => (v.progress >= 100 ? 'Concluído' : v.progress > 0 ? 'Em andamento' : 'A fazer') + ' · ' + (v.progress || 0) + '%';

  const PainelDoQuadro = criarPainelDoQuadro(React);
  function Quadro({ acesso, semAcesso }) {
    const [, forcar] = useReducer((x) => x + 1, 0);
    const [estadoCss, setEstadoCss] = useState(() => cssPronto ? 'pronto' : 'carregando');
    const [tentativaCss, tentarCssDeNovo] = useReducer((x) => x + 1, 0);
    const [eu, setEu] = useState({ nome: '', email: '' });
    const [celular, setCelular] = useState(eCelular());
    const [vista, setVista] = useState('quadro');
    const [filtro, setFiltro] = useState({ resp: '', prazo: '', mapa: '', tag: '', estado: '', arq: false });
    const [painelEstilo, setPainelEstilo] = useState(null);
    const pincel = useRef(null);
    const fecharEstilo = () => { setPainelEstilo(null); pincel.current?.focus(); };
    const [aberto, setAberto] = useState(null); // o cartão da janela
    const acionadorDoCartao = useRef(null);
    const [menu, setMenu] = useState(null); // { tipo: 'exportar' | 'coluna' | 'mais', id, x, y }
    const [adicionando, setAdicionando] = useState(null);
    const [renomeando, setRenomeando] = useState(null); // 'quadro' | 'col:<id>'
    const [aviso, setAviso] = useState(null);
    const [sit, setSit] = useState({ estado: 'salvo', quando: new Date(), motivo: null });
    const [outro, setOutro] = useState(null);
    const arrastando = useRef(null);
    const [mira, setMira] = useState(null); // o arrasto à vista: { saindo, col, antes }
    const pedido = useRef(aberturaPedida());
    const apoiado = useRef(false);

    useEffect(() => {
      let montado = true;
      carregarCss().then((estado) => { if (montado) setEstadoCss(estado); });
      return () => { montado = false; };
    }, [tentativaCss]);
    useEffect(() => aoMudar(() => forcar()), []);
    useEffect(() => vigiarCelular(setCelular), []);
    useEffect(() => { const f = (e) => setAberto(e.detail); document.addEventListener('quadro-abrir-cartao', f); return () => document.removeEventListener('quadro-abrir-cartao', f); }, []);
    useEffect(() => { let vivo = true; quemSou(apoio).then((v) => vivo && setEu(v)); return () => { vivo = false; }; }, []);
    useEffect(() => {
      carregar(apoio, true).then(() => {
        if (pedido.current && pedido.current.cartao && !apoiado.current) { apoiado.current = true; setAberto(pedido.current.cartao); }
      });
      const G = apoio.ramifica.guarda && apoio.ramifica.guarda();
      if (!G || typeof G.aoMudarOAviso !== 'function') return undefined;
      return G.aoMudarOAviso((a) => {
        if (a.estado === 'salvando') setSit({ estado: 'salvando', quando: new Date(), motivo: null });
        else if (a.estado === 'salvo') { setSit({ estado: 'salvo', quando: new Date(), motivo: null }); setOutro(null); } else {
          setSit({ estado: 'nao-salvo', quando: new Date(), motivo: a.motivo || 'sem-rede' });
          if (a.motivo === 'versao-mais-nova') {
            const antes = new Set(loja.quadros.map((q) => q.id));
            carregar(apoio, true).then(() => { const c = loja.quadros.find((q) => !antes.has(q.id) && /\(cópia deste aparelho\)$/.test(q.titulo || '')); setOutro({ copia: c ? { id: c.id, titulo: c.titulo } : null }); });
          }
        }
      });
    }, []);
    const identidadeDoAviso = aviso?.identidade;
    useEffect(() => {
      if (!identidadeDoAviso) return undefined;
      const t = setTimeout(() => setAviso(null), 6000); return () => clearTimeout(t);
    }, [identidadeDoAviso]);
    useEffect(() => {
      const tecla = (e) => { if (e.key !== 'Escape') return; if (menu) setMenu(null); else if (aberto) setAberto(null); };
      document.addEventListener('keydown', tecla); return () => document.removeEventListener('keydown', tecla);
    }, [menu, aberto]);
    useLayoutEffect(() => {
      if (aberto) return;
      const acionador = acionadorDoCartao.current;
      acionadorDoCartao.current = null;
      if (acionador?.isConnected) {
        acionador.focus({ preventScroll: true });
        acionador.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      }
    }, [aberto]);

    const idq = pedido.current && pedido.current.id;
    const validade = apoio.validadeDosAvisos?.();
    const q = idq ? quadroPorId(idq) : null;
    const ler = !acesso || celular;
    const abrirCartao = (id, acionador) => {
      acionadorDoCartao.current = celular ? acionador : null;
      setAberto(id);
    };
    const podeMudar = () => !ler && pedido.current?.id === idq && apoio.podeMudarNaConta();
    useEffect(() => { if (ler) { setPainelEstilo(null); setMenu(null); setAdicionando(null); setRenomeando(null); arrastando.current = null; setMira(null); } }, [ler]);
    useEffect(() => {
      setAviso((anterior) => anterior?.acao && (!acesso || anterior.idq !== idq || anterior.validade !== validade)
        ? { ...anterior, acao: null }
        : anterior);
    }, [acesso, idq, validade]);
    const voltar = () => apoio.ir('lista');
    const dizer = (texto, acao) => setAviso({ identidade: Symbol(), idq, validade, texto, acao: acao && podeMudar() ? acao : null });

    if (estadoCss === 'falha' || (celular && estadoCss === 'carregando')) {
      const falhou = estadoCss === 'falha';
      // Esta saída precisa funcionar mesmo sem quadro.css.
      return h('div', { 'data-tela': 'quadro', 'data-estado': estadoCss, style: { position: 'fixed', inset: 0, zIndex: 50, background: '#fafafa', color: '#18181b', overflow: 'auto', fontFamily: 'Geist, system-ui, sans-serif' } },
        h('div', { style: { height: 56, flexShrink: 0, display: 'flex', alignItems: 'center', padding: '0 8px', background: '#fff', borderBottom: '1px solid #e4e4e7' } },
          h('button', { type: 'button', 'aria-label': 'Voltar para os mapas', title: 'Voltar para os mapas', 'data-acao-principal': true, onClick: voltar,
            style: { width: 44, height: 44, display: 'grid', placeItems: 'center', padding: 0, border: 0, borderRadius: 8, background: 'transparent', color: 'inherit', cursor: 'pointer' } },
          h('svg', { width: 18, height: 18, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true },
            CAMINHOS.voltar.map((d) => h('path', { key: d, d }))))),
        h('div', { style: { padding: 16 } },
          h('p', { role: falhou ? 'alert' : 'status' }, falhou ? 'Não consegui carregar a aparência do quadro.' : 'Carregando o quadro…'),
          falhou ? h('button', { type: 'button', style: { minHeight: 44, padding: '0 14px', border: '1px solid #e4e4e7', borderRadius: 8, background: '#fff', color: 'inherit', cursor: 'pointer' },
            onClick: () => { setEstadoCss('carregando'); tentarCssDeNovo(); } }, 'Tentar de novo') : null));
    }

    const cabecalho = (extra) => h('div', { className: 'barra' },
      celular ? null : h('button', { className: 'bt-marca', type: 'button', 'aria-label': 'Ramifica', title: 'Voltar para os mapas', onClick: voltar }, h('span', { className: 'marca-icone' }), h('span', null, 'Ramifica')),
      h('button', { className: 'ic36', type: 'button', 'aria-label': 'Voltar para os mapas', title: 'Voltar para os mapas', onClick: voltar, ...(extra && extra.principal ? { 'data-acao-principal': true } : {}) }, Ic('voltar', 18)),
      celular ? null : h('div', { className: 'linha-v' }));

    // ---------- carregando, falha, não existe ----------
    if (loja.estado === 'carregando' || loja.estado === 'vazio' || (loja.estado === 'pronta' && acesso === null)) {
      return h('div', { className: 'tela', 'data-tela': 'quadro', 'data-estado': 'carregando', 'aria-busy': 'true' }, cabecalho(),
        h('div', { className: 'area' }, h('div', { className: 'colunas', 'aria-busy': true }, [0, 1, 2].map((i) => h('div', { key: i, className: 'col-cinza' }, h('div', { className: 'esqueleto' }), h('div', { className: 'esqueleto' }))))));
    }
    if (loja.estado === 'falha') {
      return h('div', { className: 'tela', 'data-tela': 'quadro', 'data-estado': 'falha' }, cabecalho(), h('div', { className: 'area' },
        h('div', { className: 'sem-quadro' }, h('div', { className: 'falha caixa-falha', role: 'alert' }, h('div', { className: 'vazio-titulo', style: { marginTop: 0 } }, 'Não consegui abrir este quadro.'), h('div', { className: 'vazio-texto' }, 'Confira a conexão e tente de novo.'),
          h('button', { className: 'bt1', type: 'button', 'data-acao-principal': true, onClick: () => carregar(apoio, true) }, 'Tentar de novo')))));
    }
    if (!q || q.naLixeira) {
      return h('div', { className: 'tela', 'data-tela': 'quadro', 'data-estado': 'nao-existe' }, cabecalho(), h('div', { className: 'area' },
        h('div', { className: 'sem-quadro' }, h('div', null, h('div', { className: 't' }, 'Este quadro não existe nesta conta.'), h('button', { className: 'bt3', type: 'button', 'data-acao-principal': true, onClick: voltar }, 'Voltar para os mapas')))));
    }

    // ---------- o quadro ----------
    const b = q.board; const mapas = loja.mapas;
    const visual = estiloDoQuadro(b.visual);
    const estiloAberto = !ler && painelEstilo === idq;
    const agora = () => quadroPorId(idq).board;
    const mud = (fn) => { const antes = agora(); if (!podeMudar()) return antes; const depois = fn(antes); if (depois && depois !== antes) salvarQuadro(apoio, idq, depois); return antes; };
    const desfazerPara = (antes) => { if (podeMudar()) salvarQuadro(apoio, idq, antes); };
    const vistaDe = (c) => cardView(c, mapas, F);
    const vistas = (b.cards || []).map((c) => ({ c, v: vistaDe(c) })).filter((x) => !x.v.hidden);
    const porId = new Map(vistas.map((x) => [x.c.id, x]));
    const ab = aberto ? porId.get(aberto) : null;
    const fundoInerte = celular && ab ? '' : undefined;
    const donos = [...new Set(vistas.map((x) => x.v.owner).filter(Boolean))].sort();
    const ligados = [...new Map(vistas.filter((x) => x.v.linked && x.v.mapTitle && !x.v.missing).map((x) => [x.v.mapId, x.v.mapTitle])).entries()];
    const tags = boardTags(b);
    const hoje = new Date().toLocaleDateString('sv');
    const emSete = new Date(Date.now() + 7 * 864e5).toLocaleDateString('sv');
    const passa = ({ v }) => {
      if (v.archived && !(filtro.arq && !celular)) return false;
      if (filtro.resp === '__eu' ? !(eu.nome && v.owner.toLowerCase() === eu.nome.toLowerCase()) : filtro.resp && v.owner !== filtro.resp) return false;
      if (filtro.prazo === 'atrasadas' && !v.overdue) return false;
      if (filtro.prazo === 'semana' && !(v.due && v.due >= hoje && v.due <= emSete)) return false;
      if (filtro.mapa && v.mapId !== filtro.mapa) return false;
      if (filtro.tag && !(v.tags || []).includes(filtro.tag)) return false;
      if (filtro.estado === 'abertas' && v.progress >= 100) return false;
      if (filtro.estado === 'concluidas' && v.progress < 100) return false;
      return true;
    };
    const filtrando = !!(filtro.resp || filtro.prazo || filtro.mapa || filtro.tag || filtro.estado);
    const visiveis = (secId) => cardsOf(b, secId, { showArchived: true }).map((c) => porId.get(c.id)).filter(Boolean).filter(passa);
    const total = vistas.length;
    const arquivados = vistas.filter(({ v }) => v.archived).length;
    const bloqueado = (c) => (c.relations || []).some((r) => { if (r.type !== 'blockedBy') return false; const o = porId.get(r.cardId); return !!o && o.v.progress < 100; });

    // ---------- o que muda ----------
    // Um campo do cartão: o cartão solto o guarda no quadro; o ligado, na ideia (o texto, a nota e os campos da tarefa).
    const campos = (c, patch) => {
      if (!podeMudar()) return;
      if (c.ref) { const m = loja.mapas.find((x) => x.id === c.ref.mapId); if (!m || m.deletedAt || !m.nodes[c.ref.nodeId]) return; salvarMapa(apoio, aplicarNaIdeia(m, c.ref.nodeId, patch)); return; }
      mud((bd) => updateCardOwn(bd, c.id, patch));
    };
    const noFeito = (cardId) => { const bd = agora(); const s = bd.sections.find((x) => x.doneAt100); const c = bd.cards.find((x) => x.id === cardId); if (s && c && c.section !== s.id) moverCartao(cardId, s.id, null, true); };
    const moverCartao = (cardId, secId, indice, semAutos) => {
      if (!podeMudar()) return;
      const antes = agora(); const r = moveCard(antes, cardId, secId, indice); if (r.board === antes) return;
      let depois = r.board;
      if (r.enteredSection) { const s = depois.sections.find((x) => x.id === secId); depois = logCard(depois, cardId, eu.nome, 'moveu para ' + (s ? s.name : '')); }
      salvarQuadro(apoio, idq, depois);
      if (r.enteredSection && !semAutos) {
        const s = depois.sections.find((x) => x.id === secId); const c = depois.cards.find((x) => x.id === cardId); const v = vistaDe(c); const a = runAutos(s, v);
        if (Object.keys(a.patch).length) { campos(c, a.patch); dizer(a.msg); }
      }
    };
    const progresso = (c, v, valor, manual) => {
      const patch = { progress: valor };
      if (manual) patch.progressManual = true;
      if (valor >= 100 && v.progress < 100) patch.prevProgress = v.progress || 0;
      campos(c, patch);
      if (valor >= 100) noFeito(c.id);
    };
    const concluir = (c, v) => {
      if (v.progress >= 100) campos(c, { progress: v.prevProgress != null ? v.prevProgress : 0, prevProgress: null });
      else progresso(c, v, 100, false);
    };
    const checklist = (c, v, lista) => {
      const patch = { checklist: lista }; const p = chkProgress(lista);
      if (!v.progressManual && p != null) { patch.progress = p; patch.prevProgress = null; }
      campos(c, patch);
      if (patch.progress >= 100) noFeito(c.id);
    };
    const abrirNoMapa = (v) => { setAberto(null); apoio.ir('mapa', { id: v.mapId, ideia: v.nodeId, origem: 'quadro' }); };
    const desvincular = (c) => {
      const v = vistaDe(c);
      const own = { ...emptyOwn(v.text), note: v.note, owner: v.owner, due: v.due, start: v.start, priority: v.priority, progress: v.progress, progressManual: v.progressManual, prevProgress: v.prevProgress, checklist: v.checklist, subtasks: v.subtasks, comments: v.comments, time: v.time, watchers: v.watchers };
      const antes = mud((bd) => ({ ...bd, cards: bd.cards.map((x) => (x.id === c.id ? { ...x, ref: null, own } : x)) }));
      dizer('Cartão desvinculado. A tarefa continua no mapa.', ['Desfazer', () => desfazerPara(antes)]);
    };
    const arquivar = (c) => {
      const on = !c.archived; const antes = mud((bd) => logCard(archiveCard(bd, c.id, on), c.id, eu.nome, on ? 'arquivou' : 'desarquivou'));
      dizer(on ? 'Cartão arquivado' : 'Cartão desarquivado', ['Desfazer', () => desfazerPara(antes)]); setMenu(null);
    };
    const apagar = (c) => {
      setMenu(null); setAberto(null);
      const antes = mud((bd) => deleteCard(bd, c.id)); dizer('Cartão apagado', ['Desfazer', () => desfazerPara(antes)]);
    };
    const novoCartao = (secId, texto) => { const t = String(texto || '').trim(); if (!t) return; mud((bd) => addCard(bd, secId, { own: { text: t } }, uid, eu.nome)); };
    const exportar = (como) => {
      if (!podeMudar()) return;
      setMenu(null); const nome = F.slug(b.title || 'quadro');
      if (como === 'csv') { F.download(nome + '.csv', boardCsv(b, mapas, F), 'text/csv;charset=utf-8'); dizer('CSV exportado'); } else if (como === 'xlsx') {
        const r = boardRows(b, mapas, F); F.download(nome + '.xlsx', tableXlsx(r.header, r.rows, 'Quadro')); dizer('Excel exportado');
      } else { F.download(nome + '.ramifica-board.json', boardJson(b, mapas, F), 'application/json'); dizer('Arquivo exportado'); }
    };

    // ---------- a barra ----------
    const salvando = sit.estado === 'salvando';
    const situacao = ler ? h('div', { className: 'sit olhar' }, Ic('olho', 13), h('span', null, 'Só para olhar'))
      : sit.estado === 'nao-salvo' ? h('div', { className: 'sit' }, h('span', { style: { color: 'oklch(0.5 0.11 70)' } }, Ic('nuvem', 13)), h('span', { className: 'nao-salvo' }, 'Não salvo'))
        : salvando ? h('div', { className: 'sit' }, h('span', { className: 'rodinha escura', style: { width: 11, height: 11 } }), h('span', null, 'Salvando...'))
          : h('div', { className: 'sit' }, h('span', { style: { color: 'oklch(0.6 0.15 150)' } }, Ic('visto', 13, { strokeWidth: 2.6 })), h('span', null, 'Salvo às ' + hora(sit.quando)));
    const tituloEl = renomeando === 'quadro' ? h('input', { className: 't', autoFocus: true, defaultValue: b.title, 'aria-label': 'Renomear quadro', style: { fontFamily: 'inherit' },
      onBlur: (e) => { const t = e.target.value.trim(); setRenomeando(null); if (t && t !== b.title) mud((bd) => ({ ...bd, title: t })); },
      onKeyDown: (e) => { if (e.key === 'Enter') e.target.blur(); else if (e.key === 'Escape') { e.target.value = b.title; setRenomeando(null); } } })
      : ler ? h('span', { className: 't' }, b.title) : h('button', { className: 't', type: 'button', title: 'Renomear quadro', onClick: () => setRenomeando('quadro') }, b.title);
    const abas = h('div', { className: 'abas-q', role: 'tablist' }, [['quadro', 'Quadro'], ['lista', 'Lista']].map(([id, t]) => h('button', { key: id, type: 'button', role: 'tab', 'aria-selected': vista === id, onClick: () => setVista(id) }, t)));
    const escolherEstilo = ler ? null : h('button', {
      ref: pincel, className: 'q-estilo-bt bt3', type: 'button', 'aria-label': 'Estilo do quadro',
      'aria-expanded': estiloAberto, 'aria-controls': estiloAberto ? 'quadro-painel-estilo' : undefined,
      title: 'Estilo do quadro · ' + nomeDoEstiloDoQuadro(b),
      onClick: () => { if (estiloAberto) fecharEstilo(); else { setMenu(null); setPainelEstilo(idq); } },
    }, h('svg', { width: 15, height: 15, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true },
      h('path', { d: 'm14 6 4 4m-8 7-3-3L18 3a2 2 0 0 1 3 3L10 17ZM7 14c-3-1-4 1-4 3 0 1-.5 2-2 3 4 1 9-1 9-3' })),
    h('span', null, 'Estilo do quadro'));
    const barra = celular
      ? h('div', { className: 'barra', inert: fundoInerte }, h('button', { className: 'ic36', type: 'button', 'aria-label': 'Voltar para os mapas', title: 'Voltar para os mapas', onClick: voltar, 'data-acao-principal': true }, Ic('voltar', 18)), h('div', { className: 'nome' }, h('span', { className: 't' }, b.title)), abas)
      : h('div', { className: 'barra' },
        h('button', { className: 'bt-marca', type: 'button', 'aria-label': 'Ramifica', title: 'Voltar para os mapas', onClick: voltar }, h('span', { className: 'marca-icone' }), h('span', null, 'Ramifica')),
        h('button', { className: 'ic36', type: 'button', 'aria-label': 'Voltar para os mapas', title: 'Voltar para os mapas', onClick: voltar, ...(ler ? { 'data-acao-principal': true } : {}) }, Ic('voltar', 18)), h('div', { className: 'linha-v' }),
        h('div', { className: 'nome' }, h('div', { className: 'nome-linha' }, tituloEl, situacao),
          h('div', { className: 'sub' }, h('span', null, plural(b.sections.length, 'coluna', 'colunas') + ' · ' + plural(total, 'cartão', 'cartões')),
            arquivados ? h('span', null, '· ' + plural(arquivados, 'arquivado', 'arquivados')) : null,
            ligados.length ? h('span', null, '· Ligado a:') : null,
            ligados.map(([mid, mt], i) => h(React.Fragment, { key: mid }, h('button', { type: 'button', onClick: () => apoio.ir('mapa', { id: mid, origem: 'quadro' }) }, mt), i < ligados.length - 1 ? h('span', { style: { marginLeft: -4 } }, ',') : null)))),
        escolherEstilo,
        ler ? null : h('div', { className: 'caixa-exp' }, h('button', { className: 'ic36', type: 'button', id: 'exportar', 'aria-label': 'Exportar quadro', title: 'Exportar quadro', 'aria-haspopup': 'menu', 'aria-expanded': !!(menu && menu.tipo === 'exportar'),
          onClick: (e) => { const r = e.currentTarget.getBoundingClientRect(); setMenu(menu && menu.tipo === 'exportar' ? null : { tipo: 'exportar', x: r.right, y: r.bottom + 4 }); } }, h(Mais3))),
        abas);

    // ---------- a faixa ----------
    let faixa = null;
    if (!celular) {
      const unica = (texto, botao, acao) => h('div', { className: 'faixa', role: 'status' }, h('div', { className: 'msg' }, Ic('nuvem', 16), h('span', null, texto)), botao ? h('button', { className: 'bt3', type: 'button', onClick: acao }, botao) : null);
      const G = apoio.ramifica.guarda && apoio.ramifica.guarda();
      if (outro) faixa = h('div', { className: 'faixa', role: 'status' }, h('div', { className: 'msg' }, h('span', null, 'Este quadro mudou em outro aparelho.' + (outro.copia ? ' O que estava aqui foi salvo como “' + outro.copia.titulo + '”.' : ''))),
        outro.copia ? h('button', { className: 'bt3', type: 'button', onClick: () => { setOutro(null); setAberto(null); pedido.current = { id: outro.copia.id, cartao: null }; forcar(); } }, 'Abrir a cópia') : null);
      else if (sit.estado === 'nao-salvo' && sit.motivo !== 'versao-mais-nova') {
        if (sit.motivo === 'nao-confere') faixa = unica('Não salvo: sua sessão acabou. Entre de novo para salvar.', 'Entrar de novo', () => apoio.ir('entrar'));
        else if (sit.motivo === 'sem-acesso') faixa = unica('Não salvo: seu acesso acabou.', 'Ver planos', () => apoio.ir('planos'));
        else faixa = unica('Não salvo: sem internet. Salva sozinho quando a conexão voltar.', 'Tentar de novo', () => { try { G && G.gravarAgora(); } catch (e) { /* a Guarda tenta de novo sozinha */ } });
      } else if (semAcesso) faixa = h('div', { className: 'faixa', role: 'status' }, h('div', { className: 'msg' }, h('span', null, (semAcesso.ultimo?.plano === 'teste' ? 'Seu teste grátis acabou.' : 'Seu plano acabou.') + ' Seus mapas ficam só para olhar, e seus alunos não os veem.')), h('button', { className: 'bt3', type: 'button', onClick: () => apoio.ir('planos') }, 'Ver planos'));
    }

    // ---------- os filtros ----------
    const sel = (rotulo, valor, ops, mudar) => h(Selecao, { className: 'escolha', 'aria-label': rotulo, value: valor, opcoes: ops.map(([valor, rotulo]) => ({ valor, rotulo })), onChange: mudar });
    const filtros = celular ? null : h('div', { className: 'filtros' },
      sel('Responsável', filtro.resp, [['', 'Todos os responsáveis'], ['__eu', 'Eu'], ...donos.map((d) => [d, d])], (v) => setFiltro({ ...filtro, resp: v })),
      sel('Prazo', filtro.prazo, [['', 'Qualquer prazo'], ['atrasadas', 'Atrasadas'], ['semana', 'Vencem nesta semana']], (v) => setFiltro({ ...filtro, prazo: v })),
      ligados.length ? sel('Mapa', filtro.mapa, [['', 'Todos os mapas'], ...ligados.map(([mid, mt]) => [mid, mt])], (v) => setFiltro({ ...filtro, mapa: v })) : null,
      tags.length ? sel('Tag', filtro.tag, [['', 'Todas as tags'], ...tags.map((t) => [t, '#' + t])], (v) => setFiltro({ ...filtro, tag: v })) : null,
      sel('Concluídas', filtro.estado, [['', 'Abertas e concluídas'], ['abertas', 'Só abertas'], ['concluidas', 'Só concluídas']], (v) => setFiltro({ ...filtro, estado: v })),
      h('label', { className: 'arquivados' }, h(Marcar, { checked: filtro.arq, 'aria-label': 'Mostrar arquivados', onChange: (arq) => setFiltro({ ...filtro, arq }) }), 'Mostrar arquivados'),
      filtrando ? h('button', { className: 'limpar', type: 'button', onClick: () => setFiltro({ resp: '', prazo: '', mapa: '', tag: '', estado: '', arq: filtro.arq }) }, 'Limpar filtros') : null);

    // ---------- o arrasto à vista ----------
    // O lugar do cartão arrastado sai da altura do ponteiro: antes do primeiro cartão, fora ele, cujo meio está abaixo; nenhum, no fim (null).
    // 'nada' quando é o lugar que ele já ocupa (sobre ele mesmo ou nos vãos encostados): sem linha e sem gravar. A linha e o `onDrop`
    // usam a mesma conta. O alvo é um cartão à vista, então os escondidos pelo filtro não mudam de ordem entre si.
    // A coluna vale na altura toda da área: fora da caixa dela, é a que está acima do ponteiro, com metade do vão de 14 para cada lado
    // (sem faixa morta entre duas). Mais longe, à direita da última, nenhuma: é onde se desiste.
    const colunaEm = (e) => e.target.closest?.('[data-coluna]') ?? [...e.currentTarget.querySelectorAll('[data-coluna]')].find((el) => {
      const r = el.getBoundingClientRect(); return e.clientY >= r.top && e.clientX >= r.left - 7 && e.clientX <= r.right + 7;
    });
    const lugar = (e, col, id) => {
      const secId = col.dataset.coluna;
      const alvo = [...col.querySelectorAll('[data-cartao]')].find((el) => { if (el.dataset.cartao === id) return false; const r = el.getBoundingClientRect(); return e.clientY < r.top + r.height / 2; });
      const antes = alvo ? alvo.dataset.cartao : null;
      const vis = visiveis(secId).map((x) => x.c.id); const i = vis.indexOf(id);
      return i >= 0 && antes === (vis[i + 1] ?? null) ? 'nada' : antes;
    };
    const mirar = (col, antes) => {
      const a = arrastando.current;
      if (a && a.tipo === 'cartao') setMira((m) => (m && m.saindo === a.id && m.col === col && m.antes === antes ? m : { saindo: a.id, col, antes }));
    };
    const soltar = (e, col, id) => {
      const secId = col.dataset.coluna; const antes = lugar(e, col, id); if (antes === 'nada') return;
      const i = cardsOf(agora(), secId, { showArchived: true }).filter((k) => k.id !== id).findIndex((k) => k.id === antes);
      moverCartao(id, secId, i < 0 ? null : i);
    };
    const cai = (fim) => h('i', { key: 'cai', className: 'cai' + (fim ? ' fim' : ''), 'aria-hidden': true });
    // Os dois ficam na área, não na coluna: sem coluna sob o ponteiro, o evento sobe e a tela apaga a linha.
    const passar = (e) => {
      const a = arrastando.current; const col = a && colunaEm(e); if (!col) return;
      e.preventDefault(); e.stopPropagation();
      if (a.tipo === 'cartao') mirar(col.dataset.coluna, lugar(e, col, a.id));
    };
    const largar = (e) => {
      const a = arrastando.current; const col = a && colunaEm(e); if (!col) return;
      e.preventDefault(); arrastando.current = null; setMira(null);
      const id = col.dataset.coluna;
      if (a.tipo === 'cartao') soltar(e, col, a.id); else if (a.tipo === 'coluna' && a.id !== id) mud((bd) => moveSection(bd, a.id, bd.sections.findIndex((k) => k.id === id)));
    };

    // ---------- o cartão ----------
    const cartaoEl = (x, secId) => {
      const { c, v } = x; const feito = v.progress >= 100;
      // O ícone não fala: o dado que só ele explica leva o nome para o leitor de tela.
      const fala = (nome) => ({ role: 'img', 'aria-label': nome });
      const feitos = (lista) => lista.filter((i) => i.done).length;
      const pe = [h('span', { key: 'e', title: rotuloEstado(v), style: { display: 'grid' } }, h(IconeEstado, { feito, p: v.progress || 0 }))];
      if (v.priority && PRIORIDADES[v.priority]) pe.push(h('span', { key: 'p', className: 'pri ' + v.priority, title: PRIORIDADES[v.priority][0], ...fala(PRIORIDADES[v.priority][0]) }));
      if (v.due) pe.push(h('span', { key: 'd', className: 'k-dado' + (v.overdue ? ' atrasado' : ''), title: v.overdue ? 'Prazo vencido' : 'Prazo', ...fala((v.overdue ? 'Prazo vencido: ' : 'Prazo: ') + curto(v.due)), style: { fontVariantNumeric: 'tabular-nums' } }, v.overdue ? Ic('relogio', 12) : null, curto(v.due)));
      if (v.checklist.length) pe.push(h('span', { key: 'k', className: 'k-dado', title: 'Checklist', ...fala('Checklist: ' + feitos(v.checklist) + ' de ' + v.checklist.length) }, Ic('itens', 12), feitos(v.checklist) + '/' + v.checklist.length));
      if (v.note) pe.push(h('span', { key: 'n', title: 'Tem nota', style: { display: 'grid' } }, Ic('nota', 12)));
      if (bloqueado(c)) pe.push(h('span', { key: 'b', className: 'k-dado bloq' }, Ic('cadeado', 12), 'Bloqueado'));
      if (v.subtasks.length) pe.push(h('span', { key: 's', className: 'k-dado', title: 'Subtarefas', ...fala('Subtarefas: ' + feitos(v.subtasks) + ' de ' + v.subtasks.length) }, Ic('ramo', 12), feitos(v.subtasks) + '/' + v.subtasks.length));
      if (v.time && timeTotal(v.time) > 0) pe.push(h('span', { key: 't', className: 'k-dado', title: 'Tempo registrado', ...fala('Tempo registrado: ' + fmtDur(timeTotal(v.time))) }, Ic('cronometro', 12), fmtDur(timeTotal(v.time))));
      if (v.archived) pe.push(h('span', { key: 'a', className: 'k-dado' }, Ic('caixa', 12), 'Arquivado'));
      if (v.owner) pe.push(h('span', { key: 'r', className: 'resp', title: v.owner }, iniciais(v.owner)));
      const origem = v.linked && v.missing;
      const soVazio = pe.length === 1 && !(v.progress > 0); // só o círculo de "a fazer": a linha não aparece, e o leitor de tela ouve o estado
      return h('div', { key: c.id, className: 'cartao' + (feito ? ' concluido' : '') + (v.archived ? ' arquivado' : '') + (mira && mira.saindo === c.id ? ' saindo' : ''), role: 'button', tabIndex: 0, 'data-cartao': c.id, draggable: !ler, title: undefined,
        onClick: (e) => abrirCartao(c.id, e.currentTarget), onKeyDown: (e) => { if (e.key === 'Enter') abrirCartao(c.id, e.currentTarget); },
        onDragStart: (e) => { arrastando.current = { tipo: 'cartao', id: c.id }; setTimeout(() => { if (arrastando.current && arrastando.current.id === c.id) setMira((m) => m || { saindo: c.id, col: null, antes: null }); }, 0); try { e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', c.id); } catch (er) { /* sem dataTransfer */ } },
        onDragEnd: () => { arrastando.current = null; setMira(null); } },
      v.linked && !origem && v.mapTitle ? h('span', { className: 'k-mapa' }, Ic('mapa', 12), h('span', null, v.mapTitle)) : null,
      h('div', { className: 'k-titulo' + (feito ? ' feito' : '') }, h('span', { className: 'k-tx' }, v.text)),
      v.tags.length ? h('div', { className: 'k-tags' }, v.tags.map((t) => h('span', { key: t }, '#' + t))) : null,
      origem ? h('div', { className: 'k-origem' }, 'Origem removida', ler ? null : [' ·', h('button', { key: 'd', type: 'button', onClick: (e) => { e.stopPropagation(); desvincular(c); } }, 'Desvincular')]) : null,
      soVazio ? h('span', { className: 'so-leitor' }, rotuloEstado(v)) : h('div', { className: 'k-pe' }, pe));
    };

    // ---------- as colunas ----------
    const cores = b.sections.map((s) => s.color);
    const estilos = b.sections.map((s, i) => estiloDaColuna(b.visual, i, cores)); // o cartão usa a cor da paleta mais próxima da faixa
    const numero = (s, n, passou) => h('span', { className: 'c-num' + (passou ? ' c-alerta' : ''), title: passou ? 'Passou do limite de ' + plural(s.limit, 'cartão', 'cartões') : undefined }, n,
      passou ? h('span', { role: 'img', 'aria-label': 'Passou do limite de ' + plural(s.limit, 'cartão', 'cartões') }, Ic('alerta', 14)) : null);
    const colunas = h('div', { className: 'colunas' }, b.sections.map((s, i) => {
      const vis = visiveis(s.id); const n = vis.length; const passou = overLimit(b, s.id);
      if (s.collapsed && !celular) return h('button', { key: s.id, className: 'recolhida', type: 'button', title: 'Expandir coluna', style: { ...estilos[i], borderTopColor: corDaColuna(s.color) }, onClick: () => mud((bd) => updateSection(bd, s.id, { collapsed: false })) },
        h('span', { className: 'n' }, numero(s, n, passou)), h('span', { className: 'v' }, s.name));
      const destino = mira && mira.col === s.id;
      return h('div', { key: s.id, className: 'coluna' + (destino ? ' destino' : ''), 'data-coluna': s.id, style: estilos[i] },
      h('div', { className: 'cor', style: { background: corDaColuna(s.color) } }),
      h('div', { className: 'c-cab', draggable: !ler && renomeando !== 'col:' + s.id, onDragStart: (e) => { arrastando.current = { tipo: 'coluna', id: s.id }; try { e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', s.id); } catch (er) { /* sem dataTransfer */ } } },
        renomeando === 'col:' + s.id
          ? h('input', { className: 'c-nome', autoFocus: true, defaultValue: s.name, 'aria-label': 'Renomear coluna', onFocus: (e) => e.target.select(),
            onBlur: (e) => { const t = e.target.value.trim(); setRenomeando(null); if (t) mud((bd) => updateSection(bd, s.id, { name: t })); }, onKeyDown: (e) => { if (e.key === 'Enter') e.target.blur(); else if (e.key === 'Escape') { e.target.value = s.name; setRenomeando(null); } } })
          : ler ? h('span', { className: 'c-nome', title: s.name }, s.name) : h('button', { className: 'c-nome', type: 'button', title: s.name + ' · Renomear coluna', onClick: () => setRenomeando('col:' + s.id) }, s.name),
        numero(s, n, passou),
        ler ? null : h('button', { className: 'c-op', type: 'button', 'aria-label': 'Opções da coluna', title: 'Opções da coluna', 'aria-haspopup': 'menu', 'aria-expanded': !!(menu && menu.tipo === 'coluna' && menu.id === s.id),
          onClick: (e) => { const r = e.currentTarget.getBoundingClientRect(); setMenu(menu && menu.tipo === 'coluna' && menu.id === s.id ? null : { tipo: 'coluna', id: s.id, x: r.right, y: r.bottom + 4 }); } }, h(Mais3))),
      h('div', { className: 'cartoes' }, n ? [...vis.flatMap((x) => [destino && mira.antes === x.c.id ? cai() : null, cartaoEl(x, s.id)]), destino && !mira.antes ? cai(true) : null] : h('div', { className: 'vazia' }, filtrando ? 'Nenhum cartão com esses filtros' : 'Nenhum cartão ainda')),
      ler ? h('div', { style: { height: 8 } })
        : h('div', { className: 'pe-col' }, adicionando === s.id
          ? h(NovoCartao, { onCriar: (t) => novoCartao(s.id, t), onFechar: () => setAdicionando(null) })
          : h('button', { className: 'adicionar', type: 'button', onClick: () => setAdicionando(s.id), ...(i === 0 ? { 'data-acao-principal': true } : {}) }, '+ Adicionar cartão')));
    }), ler ? null : h('button', { className: 'mais-coluna', type: 'button', onClick: () => { const novo = uid('sc'); mud((bd) => addSection(bd, bd.sections[bd.sections.length - 1].id, () => novo)); setRenomeando('col:' + novo); } }, '+ Coluna'));

    // ---------- a aba Lista ----------
    const todos = b.sections.flatMap((s, i) => visiveis(s.id).map((x) => ({ ...x, s, estilo: estilos[i] })));
    const tabela = h(React.Fragment, null,
      h('div', { className: 'tabela' }, h('div', { className: 't-linha t-cab' }, ['Título', 'Coluna', 'Responsável', 'Prazo', 'Progresso', 'Mapa'].map((t) => h('span', { key: t }, t))),
        todos.length ? todos.map(({ c, v, s, estilo }) => h('button', { key: c.id, className: 't-linha' + (v.archived ? ' arquivado' : ''), style: estilo, type: 'button', 'data-cartao': c.id, onClick: () => setAberto(c.id) },
          h('span', { className: v.progress >= 100 ? 'feito' : undefined }, h('span', { className: 'k-tx' }, v.text), v.archived ? h('span', { className: 'so-leitor' }, ' (arquivado)') : null), h('span', { className: 't-col' }, h('i', { style: { background: corDaColuna(s.color) } }), h('span', null, s.name)),
          h('span', { className: 't-sec' }, v.owner), h('span', { className: v.overdue ? 't-atraso' : undefined }, curto(v.due)), h('span', { className: 't-sec' }, (v.progress || 0) + '%'), h('span', { className: 't-sec' }, v.linked && !v.missing ? v.mapTitle : '')))
          : h('div', { className: 't-vazio' }, 'Nenhum cartão com esses filtros.')),
      h('div', { className: 'lista-cel' }, todos.map(({ c, v, s, estilo }) => h('button', { key: c.id, type: 'button', className: v.archived ? 'arquivado' : undefined, style: estilo, 'data-cartao': c.id, onClick: (e) => abrirCartao(c.id, e.currentTarget) },
        h('span', { className: 'a' + (v.progress >= 100 ? ' feito' : '') }, h('span', { className: 'k-tx' }, v.text), v.archived ? h('span', { className: 'so-leitor' }, ' (arquivado)') : null), h('span', { className: 'b' }, visual ? h('i', { className: 'lista-cor', style: { backgroundColor: corDaColuna(s.color) } }) : null,
          s.name, v.due ? ' · ' : null, v.due ? h('span', { className: v.overdue ? 'atrasado' : undefined }, curto(v.due)) : null, ' · ' + (v.progress || 0) + '%')))));

    // ---------- os menus ----------
    const itemMenu = (t, fn, cls) => h('button', { key: t, className: 'menu-item' + (cls ? ' ' + cls : ''), type: 'button', style: { fontSize: 13, minHeight: 32 }, onClick: fn }, t);
    let janelaMenu = null;
    if (!ler && menu) {
      const pos = { position: 'fixed', top: Math.min(menu.y, window.innerHeight - 40), left: Math.max(8, menu.x - (menu.tipo === 'exportar' ? 260 : menu.tipo === 'coluna' ? 240 : 200)), minWidth: menu.tipo === 'exportar' ? 260 : menu.tipo === 'coluna' ? 240 : 200, maxHeight: '80vh', overflow: 'auto' };
      let conteudo = null;
      if (menu.tipo === 'exportar') conteudo = [itemMenu('Exportar CSV', () => exportar('csv')), itemMenu('Exportar Excel (.xlsx)', () => exportar('xlsx')), itemMenu('Arquivo nativo (.ramifica-board.json)', () => exportar('json'))];
      else if (menu.tipo === 'coluna') {
        const s = b.sections.find((x) => x.id === menu.id);
        if (s) conteudo = h(MenuColuna, { s, i: b.sections.findIndex((x) => x.id === s.id), n: b.sections.length, mud, fechar: () => setMenu(null), renomear: () => { setMenu(null); setRenomeando('col:' + s.id); },
          apagar: () => { setMenu(null); if (b.sections.length <= 1) { dizer('O quadro precisa de pelo menos uma coluna'); return; } mud((bd) => deleteSection(bd, s.id)); } });
      } else if (menu.tipo === 'mais') {
        const c = b.cards.find((x) => x.id === menu.id);
        if (c) { const v = vistaDe(c); conteudo = [v.linked && !v.missing ? itemMenu('Abrir no mapa', () => { setMenu(null); abrirNoMapa(v); }) : null, v.linked ? itemMenu('Desvincular do mapa', () => { setMenu(null); desvincular(c); }) : null,
          itemMenu(c.archived ? 'Desarquivar' : 'Arquivar', () => arquivar(c)), h('div', { key: 'l', className: 'menu-linha' }), itemMenu('Apagar cartão', () => apagar(c), 'perigo')]; }
      }
      janelaMenu = h(React.Fragment, null, h('div', { style: { position: 'fixed', inset: 0, zIndex: 69 }, onMouseDown: () => setMenu(null) }),
        h('div', { className: 'menu', role: 'menu', style: { ...pos, zIndex: 70 } }, conteudo));
    }

    // ---------- a janela do cartão ----------
    const janela = ab ? h(JanelaDoCartao, { key: ab.c.id, c: ab.c, v: ab.v, b, ler, celular, eu, porId, bloqueado: bloqueado(ab.c), campos, checklist, progresso, concluir, moverCartao, mud, abrirNoMapa, fechar: () => setAberto(null), setMenu, dizer, vistaDe }) : null;

    const acaoDoAviso = aviso && !ler && aviso.idq === idq && aviso.validade === validade ? aviso.acao : null;
    const avisoEl = aviso ? h('div', { className: 'avisos', role: 'status' }, h('div', { className: 'aviso' },
      h('span', null, aviso.texto),
      acaoDoAviso ? h('button', { type: 'button', onClick: () => {
        if (!podeMudar() || aviso.validade !== apoio.validadeDosAvisos?.()) return;
        acaoDoAviso[1]();
        setAviso(null);
      } }, acaoDoAviso[0]) : null)) : null;

    return h('div', { className: 'tela', 'data-tela': 'quadro', 'data-estado': 'pronta', onDragOver: () => mirar(null, null) }, barra, faixa, filtros,
      h('div', { className: 'q-palco', inert: fundoInerte },
        h('div', { className: 'area', 'data-visual-quadro': visual ? 'aplicado' : undefined, style: visual, onDragOver: passar, onDrop: largar }, vista === 'lista' ? tabela : h(React.Fragment, null, colunas, ler ? null : h('div', { className: 'dica-fim' }, 'Arraste cartões entre colunas. No mapa, use Alt+Shift+T para enviar uma ideia.'))),
        estiloAberto ? h(PainelDoQuadro, { key: idq, quadro: b, meusEstilos: apoio.meusEstilos?.(), pincel, fechar: fecharEstilo,
          aplicar: (v, nome) => mud((bd) => mudarVisualDoQuadro(bd, v, nome)) }) : null),
      janelaMenu, janela, avisoEl);
  }

  // ---------- o campo de novo cartão ----------
  function NovoCartao({ onCriar, onFechar }) {
    const ref = useRef(null); const [t, setT] = useState('');
    useEffect(() => { if (ref.current) ref.current.focus(); }, []);
    const criar = () => { if (!t.trim()) { onFechar(); return; } onCriar(t); setT(''); if (ref.current) ref.current.focus(); };
    return h('div', { className: 'novo-cartao' },
      h('textarea', { ref, rows: 2, value: t, placeholder: 'Título do cartão + Enter', 'aria-label': 'Título do cartão', onChange: (e) => setT(e.target.value),
        onKeyDown: (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); criar(); } else if (e.key === 'Escape') { e.stopPropagation(); onFechar(); } } }),
      h('div', { style: { display: 'flex', gap: 6, alignItems: 'center' } }, h('button', { className: 'bt1', type: 'button', onClick: criar }, 'Adicionar'), h('span', { className: 'esc-fecha' }, 'Esc fecha')));
  }

  // ---------- o menu da coluna ----------
  function MenuColuna({ s, i, n, mud, fechar, renomear, apagar }) {
    const [tipo, setTipo] = useState('done'); const [valor, setValor] = useState('');
    const btn = { fontSize: 13, minHeight: 32 };
    const regra = (r) => (r.type === 'done' ? 'Marcar concluída' : r.type === 'owner' ? 'Responsável: ' + r.value : 'Prazo: hoje + ' + r.value);
    const autos = s.autos || [];
    return h(React.Fragment, null,
      h('button', { className: 'menu-item', type: 'button', style: btn, onClick: renomear }, 'Renomear'),
      h('div', { style: { display: 'flex', gap: 6, padding: '8px 10px' } }, COL_COLORS.map((c) => h('button', { key: c, type: 'button', 'aria-label': 'Cor ' + c, onClick: () => mud((bd) => updateSection(bd, s.id, { color: c })), style: { width: 20, height: 20, borderRadius: 99, border: 'none', background: c, cursor: 'pointer', padding: 0, boxShadow: c === s.color ? '0 0 0 2px #fff,0 0 0 4px ' + c : 'none' } }))),
      h('label', { style: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, padding: '4px 10px', fontSize: 13 } }, 'Limite de cartões',
        h('input', { type: 'number', min: 0, placeholder: 'Sem', defaultValue: s.limit == null ? '' : s.limit, 'aria-label': 'Limite de cartões', style: { width: 64, height: 28, padding: '0 6px', border: '1px solid #e4e4e7', borderRadius: 6, fontSize: 12.5 },
          onBlur: (e) => { const v = e.target.value; if ((v === '' ? null : Math.max(0, Math.round(+v))) !== s.limit) mud((bd) => updateSection(bd, s.id, { limit: v })); } })),
      h('button', { className: 'menu-item', type: 'button', style: btn, onClick: () => mud((bd) => updateSection(bd, s.id, { doneAt100: !s.doneAt100 })) }, h('span', null, 'Coluna de concluídas'), h('span', { style: { color: '#71717a', fontSize: 12 } }, s.doneAt100 ? 'Ligada' : 'Desligada')),
      h('button', { className: 'menu-item', type: 'button', style: btn, onClick: () => { mud((bd) => updateSection(bd, s.id, { collapsed: true })); fechar(); } }, 'Recolher'),
      h('div', { style: { display: 'flex', gap: 4 } },
        h('button', { className: 'menu-item', type: 'button', style: { ...btn, color: i === 0 ? '#d4d4d8' : '#18181b' }, disabled: i === 0, onClick: () => mud((bd) => moveSection(bd, s.id, i - 1)) }, '← Mover'),
        h('button', { className: 'menu-item', type: 'button', style: { ...btn, justifyContent: 'flex-end', color: i === n - 1 ? '#d4d4d8' : '#18181b' }, disabled: i === n - 1, onClick: () => mud((bd) => moveSection(bd, s.id, i + 1)) }, 'Mover →')),
      h('div', { className: 'menu-linha' }), h('div', { style: { padding: '6px 10px 4px', fontSize: 11.5, fontWeight: 600, color: '#71717a' } }, 'Ao entrar nesta coluna'),
      autos.map((r, k) => h('div', { key: k, style: { display: 'flex', alignItems: 'center', gap: 6, padding: '2px 10px', fontSize: 12.5 } }, h('span', { style: { flex: 1 } }, regra(r)),
        h('button', { type: 'button', title: 'Remover regra', 'aria-label': 'Remover regra', onClick: () => mud((bd) => updateSection(bd, s.id, { autos: autos.filter((_, j) => j !== k) })), style: { width: 22, height: 22, border: 'none', background: 'transparent', color: '#a1a1aa', cursor: 'pointer' } }, '×'))),
      autos.length < 3 ? h('div', { style: { display: 'flex', gap: 4, padding: '4px 10px 6px', alignItems: 'center' } },
        h(Selecao, { className: 'escolha', 'aria-label': 'Nova regra', value: tipo, onChange: setTipo, style: { height: 28, flex: 1, fontSize: 12 },
          opcoes: [{ valor: 'done', rotulo: 'Marcar concluída' }, { valor: 'owner', rotulo: 'Responsável' }, { valor: 'due', rotulo: 'Prazo: hoje +' }] }),
        tipo !== 'done' ? h('input', { value: valor, onChange: (e) => setValor(e.target.value), placeholder: tipo === 'due' ? 'dias' : 'nome', 'aria-label': 'Valor da regra', style: { width: 62, height: 28, padding: '0 6px', border: '1px solid #e4e4e7', borderRadius: 6, fontSize: 12 } }) : null,
        h('button', { type: 'button', 'aria-label': 'Adicionar regra', onClick: () => { if (tipo !== 'done' && String(valor).trim() === '') return; mud((bd) => updateSection(bd, s.id, { autos: [...autos, { type: tipo, ...(tipo === 'done' ? {} : { value: tipo === 'due' ? String(Math.max(0, +valor || 0)) : String(valor).trim() }) }] })); setValor(''); },
          style: { height: 28, padding: '0 8px', border: 'none', background: '#18181b', color: '#fafafa', borderRadius: 6, fontSize: 12, cursor: 'pointer' } }, '+')) : null,
      h('div', { className: 'menu-linha' }), h('button', { className: 'menu-item perigo', type: 'button', style: btn, onClick: apagar }, 'Apagar coluna'));
  }

  // ---------- a janela do cartão ----------
  function JanelaDoCartao({ c, v, b, ler, celular, eu, porId, bloqueado, campos, checklist, progresso, concluir, moverCartao, mud, abrirNoMapa, fechar, setMenu, dizer, vistaDe }) {
    const [ativ, setAtiv] = useState('tudo'); const [, tic] = useReducer((x) => x + 1, 0);
    const [rel, setRel] = useState({ tipo: 'blockedBy', outro: '' });
    const rodando = !!(v.time && v.time.runStart);
    useEffect(() => { if (!rodando) return undefined; const t = setInterval(tic, 1000); return () => clearInterval(t); }, [rodando]);
    const ligado = v.linked && !v.missing; const origem = v.linked && v.missing;
    const secao = b.sections.find((s) => s.id === c.section) || b.sections[0];
    const feito = v.progress >= 100;
    const mudarCampo = (patch) => campos(c, patch);
    const log = (texto) => mud((bd) => logCard(bd, c.id, eu.nome, texto));
    const lista = v.checklist; const subs = v.subtasks;
    const hist = [
      ...(c.activity || []).map((a) => ({ k: 'h', by: a.by, text: a.text, at: a.at })),
      ...(v.comments || []).map((m) => ({ k: 'c', by: m.by, text: m.text, at: m.at })),
    ].filter((x) => ativ === 'tudo' || x.k === 'h').sort((x, y) => (y.at || 0) - (x.at || 0));
    const total = timeTotal(v.time);

    const topo = celular
      ? h('button', { className: 'fechar', type: 'button', autoFocus: true, 'aria-label': 'Fechar', title: 'Fechar', onClick: fechar }, Ic('fechar'))
      : [
        ler ? null : h('button', { key: 'f', className: 'bt-feito' + (feito ? ' on' : ''), type: 'button', onClick: () => concluir(c, v) }, feito ? '✓ Concluída · reabrir' : 'Marcar como concluída'),
        ler ? null : h('label', { key: 'a', className: 'atribuir' }, Ic('pessoaUma', 15), h(Sugestoes, { key: c.id, placeholder: 'Atribuir', defaultValue: v.owner, 'aria-label': 'Atribuir', opcoes: [...new Set([...porId.values()].map((x) => x.v.owner).filter(Boolean))], aoConfirmar: (t) => { if (t !== v.owner) { mudarCampo({ owner: t }); log(t ? 'atribuiu a ' + t : 'removeu responsável'); } } })),
        h('div', { key: 'e', style: { flex: 1 } }),
        ler ? (ligado ? h('button', { key: 'm', className: 'bt3', type: 'button', onClick: () => abrirNoMapa(v) }, 'Abrir no mapa') : null)
          : h('button', { key: 'm', className: 'ic32', type: 'button', id: 'mais-acoes', 'aria-label': 'Mais ações', title: 'Mais ações', 'aria-haspopup': 'menu', onClick: (e) => { const r = e.currentTarget.getBoundingClientRect(); setMenu({ tipo: 'mais', id: c.id, x: r.right, y: r.bottom + 4 }); } }, h(Mais3)),
        h('button', { key: 'x', className: 'ic32', type: 'button', 'aria-label': 'Fechar', title: 'Fechar (Esc)', onClick: fechar }, Ic('fechar')),
      ];

    const blocoChecklist = lista.length || !ler ? h('div', { style: { display: 'flex', flexDirection: 'column', gap: 6 } },
      h('div', { className: 'jc-rot' }, h('span', null, 'Checklist'), h('span', null, lista.length ? lista.filter((i) => i.done).length + '/' + lista.length : '')),
      lista.map((it, k) => h('div', { key: it.id || k, className: 'jc-item' }, ler ? h('span', { style: { color: '#a1a1aa' } }, '·') : h(Marcar, { id: 'checklist-' + c.id + '-' + k, checked: !!it.done, 'aria-label': it.text, onChange: () => checklist(c, v, lista.map((x, j) => (j === k ? { ...x, done: !x.done } : x))) }),
        h(ler ? 'span' : 'label', { htmlFor: ler ? undefined : 'checklist-' + c.id + '-' + k, style: { color: it.done ? '#a1a1aa' : '#18181b', textDecoration: it.done ? 'line-through' : 'none', cursor: ler ? undefined : 'pointer' } }, it.text), ler ? null : h('button', { className: 'x', type: 'button', title: 'Remover item', 'aria-label': 'Remover item', onClick: () => checklist(c, v, lista.filter((_, j) => j !== k)) }, '×'))),
      ler ? null : h('input', { className: 'jc-add', placeholder: '+ Novo item + Enter', 'aria-label': 'Novo item do checklist', onKeyDown: (e) => { if (e.key === 'Enter' && e.target.value.trim()) { checklist(c, v, [...lista, { id: uid('ck'), text: e.target.value.trim(), done: false }]); e.target.value = ''; } } })) : null;

    const blocoSubs = h('div', { style: { display: 'flex', flexDirection: 'column', gap: 6 } },
      h('div', { className: 'jc-rot' }, h('span', null, 'Subtarefas'), h('span', null, subs.length ? subs.filter((i) => i.done).length + '/' + subs.length : '')),
      subs.map((st, k) => h('div', { key: st.id || k, className: 'jc-sub' },
        ler ? null : h(Marcar, { id: 'subtarefa-' + c.id + '-' + k, checked: !!st.done, 'aria-label': st.text, onChange: () => mudarCampo({ subtasks: subs.map((x, j) => (j === k ? { ...x, done: !x.done } : x)) }) }),
        h(ler ? 'span' : 'label', { className: 'tx', htmlFor: ler ? undefined : 'subtarefa-' + c.id + '-' + k, style: { cursor: ler ? undefined : 'pointer' } }, st.text),
        ler ? h('span', { style: { fontSize: 12, color: '#71717a' } }, [st.owner, curto(st.due)].filter(Boolean).join(' · '))
          : [h('input', { key: 'o', defaultValue: st.owner || '', placeholder: 'Responsável', style: { width: 110 }, 'aria-label': 'Responsável', onBlur: (e) => mudarCampo({ subtasks: subs.map((x, j) => (j === k ? { ...x, owner: e.target.value.trim() } : x)) }) }),
            h(Data, { key: 'd', value: st.due || '', 'aria-label': 'Prazo', onChange: (dia) => mudarCampo({ subtasks: subs.map((x, j) => (j === k ? { ...x, due: dia } : x)) }) })])),
      ler ? null : h('input', { className: 'jc-add', placeholder: '+ Nova subtarefa + Enter', 'aria-label': 'Nova subtarefa', onKeyDown: (e) => { if (e.key === 'Enter' && e.target.value.trim()) { mudarCampo({ subtasks: [...subs, { id: uid('st'), text: e.target.value.trim(), done: false, owner: '', due: '' }] }); e.target.value = ''; } } }));

    const blocoAtividade = h('div', { className: 'ativ' },
      h('div', { className: 'ativ-cab' }, h('b', null, 'Atividade'), h('div', { className: 'ativ-abas' }, [['tudo', 'Tudo'], ['hist', 'Só histórico']].map(([id, t]) => h('button', { key: id, type: 'button', 'aria-selected': ativ === id, onClick: () => setAtiv(id) }, t)))),
      ler ? null : h('textarea', { rows: 3, placeholder: 'Clique para adicionar um comentário (Enter envia, Shift+Enter quebra linha)', 'aria-label': 'Comentário',
        onKeyDown: (e) => { if (e.key === 'Enter' && !e.shiftKey && e.target.value.trim()) { e.preventDefault(); mudarCampo({ comments: [...(v.comments || []), { id: uid('c'), by: eu.nome || 'Alguém', text: e.target.value.trim(), at: Date.now() }] }); e.target.value = ''; } } }),
      hist.map((x, k) => h('div', { key: k, className: 'hist' }, h('b', null, x.by || 'Alguém'), ' ' + (x.k === 'c' ? 'comentou: ' : '') + x.text + ' · ' + quando(x.at))));

    const esq = h('div', { className: 'jc-esq' },
      origem ? h('div', { className: 'origem' }, 'A ideia de origem foi apagada ou o mapa está na lixeira. Restaure o mapa ou desvincule o cartão pelo menu ⋯.') : null,
      ler || ligado || origem ? h('div', { className: 'jc-titulo' }, v.text)
        : h('input', { className: 'jc-titulo', defaultValue: v.text, 'aria-label': 'Título', style: { border: 'none', outline: 'none', background: 'transparent', width: '100%', padding: 0, font: 'inherit' }, onBlur: (e) => { const t = e.target.value.trim(); if (t && t !== v.text) mudarCampo({ text: t }); } }),
      ler ? (v.note ? h('div', { style: { fontSize: 13.5, lineHeight: 1.5, whiteSpace: 'pre-wrap' } }, v.note) : null)
        : h('textarea', { className: 'jc-desc', rows: 3, defaultValue: v.note, placeholder: 'Clique para adicionar uma descrição', 'aria-label': 'Descrição', onBlur: (e) => { if (e.target.value !== v.note) mudarCampo({ note: e.target.value }); } }),
      blocoChecklist, bloqueado ? h('div', { className: 'bloqueado' }, 'Bloqueado por um cartão ainda aberto (veja Relações).') : null, blocoSubs, blocoAtividade);

    const campo = (rot, editar, texto) => h('div', { className: 'campo-d' }, rot, ler ? h('span', { className: 'valor' }, texto || '—') : editar);
    const outros = [...porId.values()].filter((x) => x.c.id !== c.id);
    const dir = h('div', { className: 'jc-dir' },
      campo('Coluna', h(Selecao, { 'aria-label': 'Coluna', value: c.section, onChange: (valor) => moverCartao(c.id, valor, null), opcoes: b.sections.map((s) => ({ valor: s.id, rotulo: s.name })) }), secao && secao.name),
      campo('Início', h(Data, { 'aria-label': 'Início', value: v.start || '', onChange: (dia) => mudarCampo({ start: dia }) }), curto(v.start)),
      campo('Data limite', h(Data, { 'aria-label': 'Data limite', value: v.due || '', onChange: (dia) => { mudarCampo({ due: dia }); log(dia ? 'definiu prazo' : 'removeu prazo'); } }), curto(v.due)),
      campo('Prioridade', h('div', { className: 'pris' }, Object.entries(PRIORIDADES).map(([k, [t]]) => h('button', { key: k, type: 'button', title: t, 'aria-label': t, 'aria-pressed': v.priority === k, onClick: () => mudarCampo({ priority: v.priority === k ? '' : k }) }, h('span', { className: 'pri ' + k })))), v.priority && PRIORIDADES[v.priority] ? PRIORIDADES[v.priority][1] : ''),
      h('div', { className: 'campo-d' }, h('div', { className: 'prog' }, h('span', null, 'Progresso'), h('b', null, (v.progress || 0) + '%')), ler ? null : h(Deslizante, { unidade: '%', min: 0, max: 100, step: 5, value: v.progress || 0, 'aria-label': 'Progresso', onChange: (valor) => progresso(c, v, +valor, true) })),
      h('div', { className: 'campo-d' }, 'Tags', h('div', { className: 'tagz' }, (c.tags || []).map((t) => h('span', { key: t }, '#' + t, ler ? null : h('button', { type: 'button', 'aria-label': 'Tirar a tag ' + t, onClick: () => mud((bd) => setCardTags(bd, c.id, (c.tags || []).filter((x) => x !== t))), style: { border: 'none', background: 'transparent', cursor: 'pointer', color: '#a1a1aa', padding: 0 } }, '×')))),
        ler ? ((c.tags || []).length ? null : h('span', { className: 'valor' }, '—')) : h('input', { placeholder: 'Nova tag + Enter', 'aria-label': 'Nova tag', onKeyDown: (e) => { if (e.key === 'Enter' && e.target.value.trim()) { mud((bd) => setCardTags(bd, c.id, [...(c.tags || []), e.target.value.replace(/^#/, '')])); e.target.value = ''; } } })),
      ler ? campo('Tempo', null, total ? fmtDur(total) : '0:00')
        : h('div', { className: 'campo-d' }, 'Tempo', h('div', { className: 'tempo' }, h('b', null, fmtDur(total)),
          h('button', { type: 'button', className: rodando ? 'rodando' : '', onClick: () => {
            if (rodando) { const t = { ...v.time, total: timeTotal(v.time), runStart: null, runBy: null }; mudarCampo({ time: t }); log('registrou ' + fmtDur(timeTotal(v.time) - (v.time.total || 0)) + ' de trabalho'); } else { mudarCampo({ time: { total: (v.time && v.time.total) || 0, runStart: Date.now(), runBy: eu.nome || null, log: (v.time && v.time.log) || [] } }); log('iniciou o cronômetro'); } } }, rodando ? 'Pausar' : 'Iniciar'),
          total ? h('button', { type: 'button', className: 'zerar', title: 'Zerar', onClick: () => { mudarCampo({ time: null }); log('zerou o cronômetro'); } }, 'Zerar') : null)),
      h('div', { className: 'campo-d' }, 'Relações',
        (c.relations || []).map((r) => { const o = porId.get(r.cardId); return o ? h('div', { key: r.cardId, className: 'rel' }, h('span', null, REL_TYPES[r.type] || r.type), h('button', { type: 'button', onClick: () => { /* abre o outro cartão */ document.dispatchEvent(new CustomEvent('quadro-abrir-cartao', { detail: r.cardId })); } }, o.v.text),
          ler ? null : h('button', { type: 'button', 'aria-label': 'Tirar a relação', onClick: () => { mud((bd) => removeRelation(bd, c.id, r.cardId)); log('removeu uma relação'); }, style: { flex: 'none', color: '#a1a1aa' } }, '×')) : null; }),
        ler ? ((c.relations || []).length ? null : h('span', { className: 'valor' }, '—'))
          : h('div', { className: 'rel-add' }, h(Selecao, { 'aria-label': 'Tipo de relação', value: rel.tipo, onChange: (tipo) => setRel({ ...rel, tipo }), opcoes: Object.entries(REL_TYPES).map(([valor, rotulo]) => ({ valor, rotulo })) }),
            h(Selecao, { 'aria-label': 'Cartão', value: rel.outro, onChange: (outro) => setRel({ ...rel, outro }),
              opcoes: [{ valor: '', rotulo: 'Escolher cartão…' }, ...outros.map((x) => ({ valor: x.c.id, rotulo: x.v.text }))] }),
            h('button', { type: 'button', onClick: () => { if (!rel.outro) return; mud((bd) => logCard(addRelation(bd, c.id, rel.tipo, rel.outro), c.id, eu.nome, 'adicionou uma relação')); setRel({ ...rel, outro: '' }); } }, 'Adicionar relação'))),
      ligado ? h('div', { className: 'jc-pe' }, 'Ligado ao mapa: o título, a descrição e os campos são os da ideia. Apagar o cartão mantém a tarefa no mapa.') : null);

    return h('div', { className: 'jc-fundo', onMouseDown: (e) => { if (e.target === e.currentTarget) fechar(); } },
      h('div', { className: 'jc', role: 'dialog', 'aria-modal': 'true', 'aria-label': v.text },
        h('div', { className: 'jc-topo' }, topo), h('div', { className: 'jc-corpo' }, esq, dir),
        celular && ligado ? h('div', { className: 'jc-abrir' }, h('button', { className: 'bt3', type: 'button', onClick: () => abrirNoMapa(v) }, 'Abrir no mapa')) : null));
  }

  return Quadro;
}
