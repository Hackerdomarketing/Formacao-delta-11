import { nomeDoEstiloDoQuadro } from '../../lib/estilo-quadro.js';
import { miniaturaQuadro } from '../../lib/miniatura.js';
import { COMMUNITY, STYLE_ORDER, STYLES } from '../../lib/styles.js';
import { assinaturaVisual, nomeVisual, visualGuardado } from '../../lib/visual-guardado.js';

const prontos = STYLE_ORDER.map((id) => ({ id, nome: STYLES[id].label, visual: id }));
const comunidade = COMMUNITY.map((c) => ({ id: c.id, nome: c.name, visual: { ...c.visual, origemDesign: c.id } }));
const amostra = {
  sections: [{ id: 'a', color: '#a1a1aa' }, { id: 'b', color: '#2f6fdb' }, { id: 'c', color: '#2f9e44' }],
  cards: [{ section: 'a' }, { section: 'a' }, { section: 'a' }, { section: 'b' }, { section: 'b' }, { section: 'c' }],
};
const normal = (v) => v.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase('pt-BR').trim();

export function criarPainelDoQuadro(React) {
  const h = React.createElement;
  return function PainelDoQuadro({ quadro, meusEstilos, aplicar, fechar, pincel }) {
    const [busca, setBusca] = React.useState('');
    const painel = React.useRef(null);
    const campo = React.useRef(null);
    const fecharAtual = React.useRef(fechar);
    fecharAtual.current = fechar;
    React.useEffect(() => {
      campo.current?.focus();
      const fora = (e) => {
        if (!painel.current?.contains(e.target) && !pincel.current?.contains(e.target)) fecharAtual.current();
      };
      const sair = (e) => {
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); fecharAtual.current(); }
      };
      document.addEventListener('click', fora);
      document.addEventListener('keydown', sair, true);
      return () => {
        document.removeEventListener('click', fora);
        document.removeEventListener('keydown', sair, true);
      };
    }, [pincel]);

    const pessoais = (meusEstilos || []).map((v) => ({
      id: v.id, nome: nomeVisual(v.name), visual: visualGuardado(v.visual),
    })).filter((v) => v.nome && v.visual);
    const grupos = [['Prontos', prontos], ['Comunidade', comunidade], ['Meus estilos', pessoais]];
    const procurado = normal(busca);
    const nomeAtivo = nomeDoEstiloDoQuadro(quadro);
    const chaveAtiva = assinaturaVisual(visualGuardado(quadro.visual) || 'grafite');
    const eAtivo = (v) => {
      if (v.nome !== nomeAtivo) return false;
      if (assinaturaVisual(v.visual) === chaveAtiva) return true;
      // Quadros com o objeto da Comunidade sem a origem explícita continuam reconhecíveis.
      const { origemDesign, ...semOrigem } = typeof v.visual === 'object' ? v.visual : {};
      return !!origemDesign && assinaturaVisual(semOrigem) === chaveAtiva;
    };
    const botao = (v) => {
      const ativo = eAtivo(v);
      return h('button', {
        key: v.id, type: 'button', 'data-estilo-quadro': v.id, 'aria-label': v.nome, 'aria-pressed': ativo,
        onClick: () => { if (!ativo) aplicar(v.visual, v.nome); },
      }, miniaturaQuadro(h, { ...amostra, visual: v.visual }, true),
      h('span', null, v.nome, ativo ? h('span', { className: 'q-estilo-visto', 'aria-hidden': true }, ' ✓') : null));
    };
    const filtrados = grupos.map(([nome, opcoes]) => [nome, opcoes.filter((v) => normal(v.nome).includes(procurado))]);
    const algum = filtrados.some(([, opcoes]) => opcoes.length);
    const navegar = (e) => {
      const opcoes = [...painel.current.querySelectorAll('[data-estilo-quadro]')];
      const atual = opcoes.indexOf(e.target);
      const tecla = e.key;
      if (!opcoes.length || (atual < 0 && (e.target !== campo.current || tecla !== 'ArrowDown'))) return;
      let destino;
      switch (tecla) {
        case 'ArrowDown': destino = atual < 0 ? 0 : atual + 2; break;
        case 'ArrowUp': destino = atual - 2; break;
        case 'ArrowRight': destino = atual + 1; break;
        case 'ArrowLeft': destino = atual - 1; break;
        case 'Home': destino = 0; break;
        case 'End': destino = opcoes.length - 1; break;
        default: return;
      }
      e.preventDefault();
      opcoes[Math.max(0, Math.min(destino, opcoes.length - 1))].focus();
    };
    return h('section', { ref: painel, id: 'quadro-painel-estilo', className: 'q-estilo-painel', 'aria-label': 'Estilo do quadro', onKeyDown: navegar },
      h('header', null, h('strong', null, 'Visual · ', nomeAtivo), h('button', { type: 'button', onClick: fechar, 'aria-label': 'Fechar', title: 'Fechar' }, h('svg', { className: 'ic', width: 16, height: 16, viewBox: '0 0 24 24', 'aria-hidden': true }, h('path', { d: 'M18 6 6 18' }), h('path', { d: 'm6 6 12 12' })))),
      h('input', { ref: campo, type: 'search', 'aria-label': 'Buscar estilo', placeholder: 'Buscar estilo', value: busca, onChange: (e) => setBusca(e.target.value) }),
      !algum && h('p', { role: 'status' }, 'Nenhum estilo encontrado. ', h('button', { type: 'button', onClick: () => { setBusca(''); campo.current?.focus(); } }, 'Limpar busca')),
      filtrados.map(([nome, opcoes]) => opcoes.length || (!procurado && nome === 'Meus estilos')
        ? h('section', { key: nome }, h('h3', null, nome),
          opcoes.length ? h('div', { className: 'q-estilo-grade' }, opcoes.map(botao)) : h('p', null, 'Você ainda não salvou estilos.'))
        : null));
  };
}
