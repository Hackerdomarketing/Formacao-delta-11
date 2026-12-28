// O visual do quadro. A fórmula lê o estilo do mapa já resolvido (`box`, `text`, `root`, `line`, `palette`, `family`), o arquivo
// do estilo troca o que é só dele (quadro-por-estilo/, com o manual no index.js) e o fim confere a leitura e vira variável de CSS.
import { COL_COLORS } from './boards.js';
import { arquivoDoEstilo, receitaDoArquivo } from './quadro-por-estilo/index.js';
import { avivar, balao, claridade, comAlfa, contraste, deslocado, distancia, fita, giz, legivel, ler, mancha, marcaTexto, matiz, misturar, papel, segundoTraco, sobre, sublinhado, tom, viveza } from './quadro-por-estilo/pecas.js';
import { bgStyle, branchColor, COMMUNITY, edgeStroke, fontCss, resolveStyle, STYLES } from './styles.js';
import { assinaturaVisual, corSegura, visualGuardado } from './visual-guardado.js';

export const corDaColuna = (v) => corSegura(v) ? v : '#a1a1aa';

export function nomeDoEstiloDoQuadro(quadro) {
  const v = visualGuardado(quadro.visual);
  if (!v) return STYLES.grafite.label;
  if (quadro.visualNome) return quadro.visualNome;
  return COMMUNITY.find((c) => c.id === v.origemDesign)?.name ?? STYLES[v.base || v].label;
}

// Cada letra no tamanho em que se lê igual às outras: título do cartão, nome da coluna, altura de linha e os pesos que o produto carrega.
const LETRAS = {
  geist: [14, 13, 1.4, [400, 500, 600, 700]], inter: [14, 13, 1.4, [400, 500, 600, 700]], work: [14, 13, 1.4, [400, 500, 600]],
  nunito: [14, 13.5, 1.4, [500, 600, 700, 800]], grotesk: [14, 13, 1.4, [500, 700]],
  serif: [14.5, 14, 1.45, [400, 600]], lora: [14, 14, 1.45, [400, 600]], playfair: [14, 14, 1.45, [600, 800]],
  mono: [13, 12.5, 1.45, [400, 500, 600]], jet: [13, 12.5, 1.45, [400, 600]],
  caveat: [18, 18, 1.3, [500, 700]], bangers: [16, 16, 1.4, [400]], quill: [15, 15, 1.9, [400]], kalam: [15, 15, 1.45, [400, 700]],
  patrick: [16, 16, 1.35, [400]], marker: [14, 14, 1.45, [400]], amatic: [21, 21, 1.2, [700]],
};
const letra = (id) => LETRAS[id] || LETRAS.geist;
const pesoDe = (id, pedido) => { const p = letra(id)[3]; return p.find((v) => v >= pedido) ?? p[p.length - 1]; };
const limitar = (v, a, b) => Math.min(b, Math.max(a, v));
const meio = (v) => Math.round(v * 2) / 2;

// A letra que os dados podem usar: só as que se leem miúdas, cada uma no seu tamanho. As de mão e as de cartaz ficam de fora.
const LETRAS_DOS_DADOS = { geist: 11.5, inter: 11.5, grotesk: 11.5, work: 11.5, nunito: 12, mono: 11, jet: 11, serif: 12.5, lora: 12, patrick: 13 };

// ---------- o que a receita aceita ----------
// A regra: o que a pessoa muda aparece; o que ela não tocou fica. Cada lugar diz o tipo do valor, os campos do estilo do mapa que ele
// representa (`de`) e os que só o cercam (`volta`). Quem decide é `parado`, mais abaixo.
//   par     o lugar que manda neste: a letra do círculo fica ou sai com o círculo
//   letra   é fundo de texto: sai se a cor de texto que a pessoa escolheu só se lê no fundo da fórmula
//   sempre  a fórmula não mostra este lugar, então não dá para perguntar a ela se a pessoa o tocou
//   noBloco com `margem`, a cor escrita à mão também fica quando só a volta muda;   combina  o valor já diz o que a pessoa escolheu
const lugar = (tipo) => (de = [], volta = [], mais) => ({ tipo, de, volta, ...mais });
const cor = lugar('cor'); const texto = lugar('texto');
const numero = (min, max, ...de) => ({ tipo: 'numero', min, max, de, volta: [] }); const um = (opcoes, ...de) => ({ tipo: 'um', opcoes, de, volta: [] });
const TRACOS = ['solid', 'dashed', 'dotted']; const FONTES = Object.keys(LETRAS);
const FUNDO = ['bg.color']; const EM_VOLTA_DO_LIMITE = ['bg.color', 'root.bg']; const NO_CARTAO = ['bg.color', 'box.fill', 'box.bgColor', 'palette']; const DESENHO = ['bg.color', 'palette'];
const SINAL = lugar('sinal')(['family', 'box.fill', 'line.color'], DESENHO);
const sempre = () => true;
const LUGARES = {
  area: { fundo: cor(['bg.color']), padrao: texto(['bg.pattern', 'bg.patternColor'], FUNDO), tamanho: texto(['bg.pattern']), texto: cor(['text.color', 'text.muted'], FUNDO) },
  coluna: {
    fundo: cor([], FUNDO), padrao: texto(['bg.pattern', 'bg.patternColor'], FUNDO), tamanho: texto(['bg.pattern']), borda: cor([], FUNDO), espessura: numero(0, 6), traco: um(TRACOS),
    raio: numero(9, 22, 'box.radius'), sombra: texto([], FUNDO), texto: cor(['text.color', 'root.bg', 'root.fg'], FUNDO), secundario: cor(['text.color', 'text.muted'], FUNDO),
  },
  cabecalho: {
    fundo: cor(['root.bg', 'root.cheia'], FUNDO, { noBloco: true, sempre }), texto: cor(['root.fg', 'root.cheia'], ['bg.color', 'text.color', 'root.bg'], { noBloco: true, sempre }),
    linha: cor(['line.color', 'line.mode', 'line.shade'], DESENHO), espessura: numero(0, 6, 'line.width'), traco: um(TRACOS, 'line.dash'), ponta: um(['none', 'dot', 'arrow'], 'line.tip'),
    sinal: lugar('sinalDoCab')(['family'], ['bg.color', 'root.bg', 'root.shape'], { sempre, doBloco: ['root.bg', 'root.shape'] }), margem: numero(0, 9), raio: numero(0, 22, 'root.radius', 'root.shape'),
    limite: cor([], EM_VOLTA_DO_LIMITE), secundario: cor(['root.fg', 'root.cheia'], ['bg.color', 'text.color', 'root.bg'], { noBloco: true, sempre }),
  },
  nome: { fonte: um(FONTES, 'root.font', 'text.font'), tamanho: numero(12, 28, 'root.font', 'text.font', 'root.size'), peso: numero(100, 900, 'root.weight'), caixa: um(['none', 'uppercase'], 'text.caps'), espaco: texto(['text.caps']) },
  cartao: {
    fundo: cor(['box.fill', 'box.bgColor'], DESENHO, { letra: true }), borda: cor(['box.fill', 'box.borderColor'], DESENHO), espessura: numero(0, 6, 'box.fill', 'box.border'), traco: um([...TRACOS, 'double'], 'box.borderStyle'),
    raio: numero(9, 22, 'box.radius'), contorno: lugar('contorno')(['box.radius', 'box.fill']), sombra: texto(['box.fill', 'box.shadow', 'box.borderColor', 'line.glow'], DESENHO), sombraMouse: texto(['box.fill', 'box.shadow', 'box.borderColor', 'line.glow'], DESENHO),
    fundoMouse: cor(['box.fill', 'box.bgColor'], DESENHO, { letra: true }), folga: lugar('folga')(['box.shadow']),
    tracoMouse: um([...TRACOS, 'double'], 'box.borderStyle'), concluido: numero(0.4, 1),
  },
  titulo: { cor: cor(['text.color'], NO_CARTAO), fonte: um(FONTES, 'text.font'), tamanho: numero(12, 28, 'text.font', 'text.size'), altura: numero(1.1, 2.2, 'text.font'), peso: numero(100, 900, 'text.weight'), espaco: texto(['text.font']), caixa: { ...um(['none', 'uppercase'], 'text.caps'), sempre, combina: (v, S) => v === 'uppercase' && S.text.caps }, lado: um(['left', 'center', 'right'], 'box.textAlign') },
  dados: {
    // A letra dos dados que é a do texto do mapa sai com ela; a escolhida para descansar da letra do mapa fica.
    cor: cor(['text.muted'], NO_CARTAO), fonte: { ...um(Object.keys(LETRAS_DOS_DADOS), 'text.font'), sempre: (v, ref) => v === ref.text.font }, tamanho: { ...numero(11, 14), par: 'fonte' },
    etiqueta: cor([], NO_CARTAO), etiquetaTexto: cor([], [...NO_CARTAO, 'text.color', 'text.muted']), circulo: cor([], FUNDO), circuloTexto: cor([], FUNDO, { par: 'circulo' }), alerta: cor([], NO_CARTAO), botao: cor([], FUNDO), botaoTexto: cor([], FUNDO, { par: 'botao' }),
  },
  lista: { fundo: cor(['box.fill', 'box.bgColor'], DESENHO, { letra: true }), borda: cor(['box.fill', 'box.borderColor'], DESENHO), imagem: { ...SINAL, tipo: 'texto' }, marca: { ...SINAL, tipo: 'texto' }, regua: texto([], ['bg.color', 'line.color'], { sempre }), tinta: cor([], NO_CARTAO),
    fundoMouse: cor(['box.fill', 'box.bgColor'], DESENHO, { letra: true }),
    // Os nomes das colunas da Lista dentro de um bloco, como o do cabeçalho.
    cabecalho: cor(['root.bg', 'root.cheia'], FUNDO, { sempre, noBloco: true }), cabecalhoTexto: cor([], [], { par: 'cabecalho', sempre }), cabecalhoRaio: numero(0, 22, 'root.radius', 'root.shape'), cabecalhoSombra: texto([], FUNDO, { sempre }),
    cabecalhoImagem: texto([], [], { par: 'cabecalho', sempre }),
  },
};
// Onde a receita da fórmula deixa o valor vazio, ou ele só vale junto de outro, o que conta para saber se a pessoa tocou o lugar.
const VALE = {
  'cabecalho.raio': (r, S) => [r.cabecalho.raio, S.root.shape], 'cabecalho.limite': (r) => r.cabecalho.fundo, 'cartao.tracoMouse': (r) => r.cartao.traco,
  'coluna.raio': (r) => r.cartao.raio, 'cartao.contorno': (r) => [r.cartao.contorno, r.cartao.raio], 'cartao.fundoMouse': (r) => r.cartao.fundo, 'lista.fundoMouse': (r) => r.lista.fundo, 'dados.alerta': (r) => r.cartao.fundo,
  'lista.cabecalhoRaio': (r, S) => [r.cabecalho.raio, S.root.shape], 'titulo.cor': (r) => [r.titulo.cor, r.cartao.fundo],
  'dados.cor': (r, S) => [S.text.muted, r.cartao.fundo], 'dados.etiqueta': (r) => r.cartao.fundo, 'dados.etiquetaTexto': (r, S) => [S.text.muted, r.titulo.cor, r.cartao.fundo],
};
const DO_SINAL = ['imagem', 'linha', 'marca', 'tintas', 'folga', 'antes', 'depois', 'lista', 'previa'];
const DO_SINAL_DO_CAB = ['imagem', 'antes', 'depois'];
const par = (v) => Array.isArray(v) && v.length === 2 && v.every(Number.isFinite);
const objeto = (v) => !!v && typeof v === 'object' && !Array.isArray(v);

/** O raio de cada canto, como no `border-radius` ("20px 12px 18px 10px/12px 20px 10px 18px"), preso entre 9 e 22. `null` se não é isso. */
function contornoValido(v) {
  const um1 = (t) => {
    if (typeof t !== 'string') return null;
    const lados = t.split('/').map((l) => l.trim().split(/\s+/));
    if (lados.length > 2 || !lados.every((l) => l.length <= 4 && l.every((c) => /^\d+(\.\d+)?px$/.test(c)))) return null;
    return lados.map((l) => l.map((c) => `${limitar(parseFloat(c), 9, 22)}px`).join(' ')).join('/');
  };
  const lista = (Array.isArray(v) ? v : [v]).map(um1);
  return lista.length && lista.length <= 3 && lista.every(Boolean) ? lista : null;
}
/** O valor pronto para usar, ou `undefined` quando o formato não serve. */
function lido(lugar, v) {
  switch (lugar.tipo) {
    case 'cor': return ler(v) ? v : undefined;
    case 'numero': return Number.isFinite(v) ? limitar(v, lugar.min, lugar.max) : undefined;
    case 'um': return lugar.opcoes.includes(v) ? v : undefined;
    case 'folga': return par(v) ? v : undefined;
    case 'contorno': return contornoValido(v) ?? undefined;
    case 'sinalDoCab': return sinalValido(v, DO_SINAL_DO_CAB) ? v : undefined;
    default: return typeof v === 'string' ? v : undefined;
  }
}
const sinalValido = (v, chaves = DO_SINAL) => objeto(v) && Object.keys(v).every((k) => chaves.includes(k)) && (v.tintas === undefined || (Array.isArray(v.tintas) && v.tintas.every(ler))) && (v.folga === undefined || par(v.folga))
  && ['antes', 'depois', 'previa'].every((k) => v[k] === undefined || objeto(v[k])) && ['imagem', 'linha', 'marca', 'lista'].every((k) => v[k] === undefined || typeof v[k] === 'string');

/** A ideia central é uma caixa? A pílula e o oval são; sem forma ou em círculo, não. */
const emCaixa = (S) => !['none', 'circle'].includes(S.root.shape);
const campo = (S, caminho) => (caminho === 'root.cheia' ? String(emCaixa(S)) : JSON.stringify(caminho.split('.').reduce((o, k) => o?.[k], S)));

// ---------- a cor de cada coluna ----------
const semCor = (c) => viveza(c) < 0.04;
// A roda das cores como o olho a divide, e não em graus: do azul ao azul-água é perto; do azul ao lilás, longe. [graus, lugar]; a volta tem 8.
const RODA = [[27, 0], [55, 1], [75, 1.25], [82, 1.75], [100, 2], [110, 2.1], [125, 2.5], [145, 3], [195, 3.95], [225, 4.3], [260, 4.6], [272, 4.75], [285, 5.6], [300, 6], [350, 7], [387, 8]];
function naRoda(c) {
  const g = matiz(c) < 27 ? matiz(c) + 360 : matiz(c);
  const i = Math.max(1, RODA.findIndex(([ate]) => g <= ate)); const [[g0, l0], [g1, l1]] = [RODA[i - 1], RODA[i]];
  return l0 + ((g - g0) / (g1 - g0)) * (l1 - l0);
}
/** Quanto duas cores se afastam: conta o tom, e só um pouco a claridade, porque a paleta pastel é sempre mais clara. */
function longe(a, b) {
  const d = Math.abs(naRoda(a) - naRoda(b));
  return Math.min(d, 8 - d) + 0.44 * Math.abs(claridade(a) - claridade(b)) + (semCor(b) ? 4 : 0);
}
/** Cada faixa de cor com a sua cor da paleta, do par mais parecido ao menos. Só repete quando a paleta acaba. */
function casar(faixas, cores) {
  const pares = [...new Set(faixas)].flatMap((f) => cores.map((c, i) => ({ f, i, d: longe(f, c) }))).sort((a, b) => a.d - b.d || (a.f < b.f ? -1 : a.f > b.f ? 1 : a.i - b.i));
  const dono = new Map(); const usadas = new Set();
  for (const { f, i } of pares) if (!dono.has(f) && !usadas.has(i)) { dono.set(f, i); usadas.add(i); }
  for (const { f, i } of pares) if (!dono.has(f)) dono.set(f, i);
  return dono;
}
// O vermelho e o rosa ficam por último na coluna cinza: ao lado do prazo vencido, pareceriam aviso. O pêssego claro não parece.
function pareceAviso(c) {
  const g = matiz(c); const d = Math.abs(g - 25);
  return !semCor(c) && (g >= 340 || g < 35 || (viveza(c) >= 0.12 && Math.min(d, 360 - d) < 45));
}
/**
 * O galho da paleta que a coluna `n` usa. Faixas de cores diferentes nunca recebem a mesma cor enquanto houver cor livre, e a ordem das
 * colunas não muda nada. A faixa sem cor (cinza) fica com o que sobra: de preferência a cor que nenhuma faixa do menu pediria, para
 * não mudar quando se cria uma coluna; depois, a mais distante das já usadas. Sem saber as faixas, vale o galho n, como no mapa.
 */
function galhoDaColuna(S, n, faixas) {
  if (!faixas?.length) return n;
  const paleta = S.palette.map((c) => sobre(c, '#ffffff'));
  const unicas = paleta.map((c, i) => ({ c, i })).filter(({ c, i }) => !paleta.slice(0, i).some((o) => distancia(o, c) < 0.03)); // a cor repetida conta uma vez
  const cores = unicas.map((u) => u.c);
  const dono = casar(faixas.filter((f) => !semCor(f)), cores);
  if (n < faixas.length && !semCor(faixas[n])) return unicas[dono.get(faixas[n])].i;
  const doMenu = new Set(casar(COL_COLORS.filter((c) => !semCor(c)), cores).values());
  const usadas = new Set(dono.values());
  for (let k = 0; k <= n && k < faixas.length; k++) {
    if (!semCor(faixas[k])) continue;
    const nota = (i) => (pareceAviso(cores[i]) ? 0 : 100) + (doMenu.has(i) ? 0 : 10) + Math.min(9, ...[...usadas].map((u) => longe(cores[u], cores[i])));
    const livres = cores.map((_, i) => i).filter((i) => !usadas.has(i)).sort((a, b) => nota(b) - nota(a) || a - b);
    if (k === n) return livres.length ? unicas[livres[0]].i : n % paleta.length;
    if (livres.length) usadas.add(livres[0]);
  }
  return n;
}

// ---------- a fórmula ----------
const LEITURA = 4.7; // o texto; pede um pouco mais que 4,5 porque a letra miúda perde força na tela
const MARCA = 3.1; // ícones, sinais, círculo e foco
// O que é feito à mão no mapa não tem canto de régua. Três contornos por estilo, que se revezam nos cartões da coluna.
const CONTORNOS = {
  doodle: ['21px 13px 19px 11px/14px 20px 12px 18px', '14px 20px 12px 18px/19px 12px 17px 13px', '18px 11px 21px 14px/12px 17px 14px 20px'],
  sketch: ['9px 13px 10px 12px/11px 9px 13px 9px', '12px 9px 13px 9px/9px 12px 9px 11px', '10px 12px 9px 13px/12px 10px 11px 9px'],
  watercolor: ['20px 14px 22px 12px/15px 21px 13px 18px', '13px 21px 14px 20px/19px 13px 20px 12px', '17px 12px 19px 15px/21px 16px 12px 20px'],
  paper: ['9px 9px 22px 9px/9px 9px 12px 9px', '9px 20px 9px 9px/9px 13px 9px 9px', '18px 9px 9px 9px/11px 9px 9px 9px'],
};
const ERGUIDA = (p) => `0 2px 6px ${comAlfa(p.escuro ? '#000000' : p.tinta, p.escuro ? 0.4 : 0.12)}`;

function formula(S, ref, galho) {
  const fundo = ler(S.bg.color)?.[3] ? sobre(S.bg.color, '#ffffff') : '#fafafa';
  const escuro = contraste(fundo, '#ffffff') > contraste(fundo, '#18181b');
  const tinta = sobre(S.text.color, fundo);
  const doGalho = sobre(branchColor(S, galho), fundo);
  const traco = sobre(edgeStroke(S, galho, 1, null), fundo);
  const padrao = bgStyle({ ...S, bg: { ...S.bg, color: fundo } });
  const desenhoDoFundo = [padrao.backgroundImage, padrao.sizes || (padrao.size ? `${padrao.size}px ${padrao.size}px` : 'auto')];
  const granulado = ['paper', 'noise', 'kraft'].includes(S.bg.pattern); // só a textura entra na coluna; malha e pauta riscariam o texto
  const branco = claridade(fundo) >= 0.995;
  const coluna = escuro ? misturar(fundo, '#000000', 0.2) : branco ? fundo : tom(fundo, viveza(fundo) > 0.05 ? -0.035 : -0.025, 1.3);

  // O cartão: a caixa do mapa quando ela existe; sem caixa, a folha do estilo, um pouco mais clara.
  const { fill, shadow } = S.box;
  const temCaixa = ['solid', 'balloon', 'outline'].includes(fill) && ler(S.box.bgColor === 'branch' ? doGalho : S.box.bgColor)?.[3] > 0;
  const folha = escuro ? misturar(fundo, tinta, 0.05) : misturar(fundo, '#ffffff', 0.6);
  let cartao = folha; let irmas = null;
  if (temCaixa || fill === 'sketch') {
    const porGalho = fill === 'sketch' || S.box.bgColor === 'branch';
    // A cor do galho fica cheia até onde os dados do cartão ainda se leem: escurece para a letra clara e clareia para a escura.
    const paraEscuro = claridade(tinta) > 0.7 || (escuro && claridade(tinta) > 0.5);
    const cheia = (c) => { let x = c; for (let i = 0; i < 60 && contraste(tinta, x) < 6; i++) x = tom(x, paraEscuro ? -0.01 : 0.01); return x; };
    cartao = porGalho ? cheia(doGalho) : sobre(S.box.bgColor, fundo);
    if (porGalho) irmas = S.palette.map((_, i) => cheia(sobre(branchColor(S, i), fundo)));
    // A caixa vazada de fábrica some na coluna: usa a folha. A cor que a pessoa escolheu fica. Vale para o quadro inteiro, e não coluna a coluna.
    if (fill === 'outline' && S.box.bgColor === ref.box.bgColor && (irmas || [cartao]).every((c) => Math.abs(claridade(c) - claridade(coluna)) < 0.09)) { cartao = folha; irmas = null; }
  }
  const comContorno = temCaixa || fill === 'doodle';
  let espessura = comContorno ? limitar(S.box.border, 0, 6) : 0;
  const bordaDoMapa = sobre(S.box.borderColor === 'branch' ? doGalho : S.box.borderColor, fundo);
  let borda = bordaDoMapa;
  const cinzaDeFabrica = !espessura && S.box.borderColor === ref.box.borderColor;
  if (fill === 'none' && S.line.mode === 'branch') { espessura = 1; borda = misturar(cartao, traco, 0.72); }
  if (!espessura && distancia(cartao, coluna) < 0.025) { espessura = 1; if (cinzaDeFabrica) borda = legivel(misturar(cartao, tinta, 0.12), [coluna], 1.2); }

  const semCaixa = !temCaixa && fill !== 'doodle' && fill !== 'sketch';
  const brilho = shadow === 'glow' || S.line.glow;
  const p = {
    escuro, tinta, cor: doGalho, irmas, tingir: S.line.mode === 'branch' || S.box.bgColor === 'branch' || S.box.borderColor === 'branch' ? doGalho : traco, bordaDoMapa, brilhoCor: S.line.glow && S.line.mode !== 'branch' ? traco : doGalho,
    sombra: shadow === 'hard' ? 'dura' : shadow === 'paper' ? 'papel' : brilho ? 'brilho' : !escuro && (shadow === 'soft' || semCaixa) ? 'leve' : 'nenhuma',
    // Papel branco e traço preto grosso: qualquer mistura dos dois daria cinza, que o mapa não tem.
    cru: branco && espessura >= 2 && viveza(borda) < 0.04,
    granulado,
  };

  // O nome da coluna leva a ideia central: a letra, o peso e a cor dela. Fundo próprio, só quando ela tem cor viva.
  const cheia = emCaixa(S) && ler(S.root.bg)?.[3] > 0 ? sobre(S.root.bg, fundo) : null;
  const viva = cheia && viveza(cheia) >= 0.12;
  const nome = cheia && !viva && contraste(cheia, coluna) >= 4.5 ? cheia : sobre(S.root.fg, coluna);
  const textoDoCab = viva ? sobre(S.root.fg, cheia) : nome;
  const letraDoNome = S.root.font || S.text.font;
  const [tamanho, , altura] = letra(S.text.font);
  const escala = (agora, antes) => limitar(agora / antes, 0.8, 1.5);
  const w = S.line.width;
  const alto = S.text.caps;
  const r = {
    area: { fundo, padrao: desenhoDoFundo[0], tamanho: desenhoDoFundo[1], texto: sobre(S.text.muted, fundo) },
    coluna: {
      fundo: coluna, padrao: granulado ? desenhoDoFundo[0] : 'none', tamanho: granulado ? desenhoDoFundo[1] : 'auto', borda: p.cru ? borda : misturar(coluna, tinta, escuro ? 0.2 : 0.13), espessura: p.cru ? 1.5 : 1,
      traco: 'solid', raio: null, sombra: 'none', texto: viva ? tinta : nome, secundario: sobre(S.text.muted, coluna),
    },
    cabecalho: {
      // A cor do galho não entra na divisória: ao lado da faixa que a pessoa escolheu, uma desmentiria a outra.
      fundo: viva ? cheia : null, texto: textoDoCab, linha: S.line.mode === 'branch' ? misturar(viva ? cheia : coluna, viva ? textoDoCab : tinta, 0.35) : traco,
      espessura: w <= 2 ? Math.max(1, meio(w)) : meio(Math.min(3, 2 + (w - 2) / 3)), traco: S.line.dash ? 'dashed' : 'solid', ponta: S.line.tip === 'dot' ? 'none' : S.line.tip, sinal: {}, secundario: null,
      // Com `margem`, o cabeçalho vira um bloco como a ideia central, e o canto dela já vem pronto.
      margem: 0, raio: ['pill', 'oval', 'circle'].includes(S.root.shape) ? 22 : limitar(S.root.radius ?? 10, 0, 22), limite: null,
    },
    nome: {
      fonte: letraDoNome, tamanho: letra(letraDoNome)[1] * escala(S.root.size, ref.root.size), peso: pesoDe(letraDoNome, Math.max(600, S.root.weight)),
      caixa: alto ? 'uppercase' : 'none', espaco: alto ? '.03em' : 'normal',
    },
    cartao: {
      fundo: cartao, borda, espessura, traco: S.box.borderStyle === 'hand' ? 'solid' : S.box.borderStyle, raio: S.box.radius,
      contorno: S.box.radius === ref.box.radius ? CONTORNOS[fill] || (fill === 'solid' && CONTORNOS[S.family]) || null : null, sombra: null, sombraMouse: null, fundoMouse: null, folga: null, tracoMouse: null, concluido: null,
    },
    // Já legível no cartão: o arquivo do estilo tira daqui réguas e contornos, que num fundo escuro da pessoa sumiriam junto com o texto escuro.
    titulo: { cor: legivel(tinta, [cartao], LEITURA), fonte: S.text.font, tamanho: tamanho * escala(S.text.size, ref.text.size), altura, peso: pesoDe(S.text.font, Math.max(500, S.text.weight)), espaco: 'normal', caixa: 'none', lado: S.box.textAlign || 'left' },
    dados: { cor: null, fonte: 'geist', tamanho: null, etiqueta: null, etiquetaTexto: null, circulo: null, circuloTexto: null, alerta: null, botao: null, botaoTexto: null },
    lista: { fundo: null, borda: null, imagem: null, marca: null, regua: null, tinta: null, fundoMouse: null, cabecalho: null, cabecalhoTexto: null, cabecalhoRaio: null, cabecalhoSombra: null, cabecalhoImagem: null },
    sinal: null,
  };
  return { r: derivar(r, S, p), p };
}

/** O que sai de outro valor, feito do valor final: a sombra tem a cor do contorno; o sinal, a do cartão; a linha da Lista, as duas. */
function derivar(r, S, p) {
  const { cartao, dados, lista } = r;
  const borda = cartao.espessura ? cartao.borda : p.bordaDoMapa;
  const leve = `0 1px 2px ${comAlfa(p.tinta, 0.1)}`;
  const daFormula = cartao.sombra === null;
  cartao.sombra ??= { dura: `3px 3px 0 ${borda}`, papel: '2px 3px 0 rgba(60,40,20,.28)', brilho: `0 0 8px ${comAlfa(p.brilhoCor, 0.5)}`, leve, nenhuma: 'none' }[p.sombra];
  cartao.folga ??= !daFormula ? [0, 0] : p.sombra === 'dura' ? [3, 3] : p.sombra === 'papel' ? [2, 3] : [0, 0];
  cartao.sombraMouse ??= daFormula && p.sombra === 'brilho' ? `0 0 14px ${comAlfa(p.brilhoCor, 0.7)}` : cartao.sombra === 'none' || cartao.sombra === leve ? ERGUIDA(p) : `${cartao.sombra},${ERGUIDA(p)}`;
  dados.tamanho ??= LETRAS_DOS_DADOS[dados.fonte];
  r.sinal ??= sinalDaFormula(S, r, p);
  // Na Lista, a cor viva do cartão a 35% sobre a folha: onze faixas cheias de ponta a ponta cansariam.
  lista.fundo ??= !p.escuro && viveza(cartao.fundo) > 0.05 ? misturar(misturar(r.area.fundo, '#ffffff', 0.85), cartao.fundo, 0.35) : cartao.fundo;
  lista.borda ??= cartao.espessura ? cartao.borda : misturar(lista.fundo, sobre(r.titulo.cor, lista.fundo), 0.14);
  lista.imagem ??= r.sinal.lista || r.sinal.imagem || 'none';
  lista.marca ??= r.sinal.marca || 'none';
  return r;
}

function sinalDaFormula(S, r, p) {
  const { fill, border } = S.box; const { cartao } = r;
  // A tinta que passa atrás do título clareia ou escurece na direção do cartão até o título se ler sobre os dois.
  const escrita = legivel(sobre(r.titulo.cor, cartao.fundo), [cartao.fundo], LEITURA);
  let aguada = p.cor;
  for (let i = 0; i < 40 && contraste(escrita, aguada) < LEITURA; i++) aguada = misturar(aguada, cartao.fundo, 0.15);
  if (fill === 'underline' || fill === 'wavy') return sublinhado(misturar(cartao.fundo, S.line.mode === 'branch' ? p.cor : p.tinta, 0.75), Math.max(1, Math.min(3, border)));
  if (fill === 'highlight') return marcaTexto(aguada);
  if (fill === 'watercolor') return mancha(aguada, cartao.fundo);
  if (fill === 'doodle') return segundoTraco(cartao.borda, 1.2, cartao.espessura);
  if (fill === 'sketch') return deslocado(cartao.espessura ? cartao.borda : p.bordaDoMapa, limitar(border, 1, 3));
  if (fill === 'balloon') return balao(cartao.espessura ? cartao.borda : cartao.fundo, cartao.fundo, cartao.espessura);
  if (S.family === 'paper' && fill === 'solid') return fita();
  if (S.family === 'chalk') return giz(p.tinta);
  if (S.family === 'quill') return papel(p.tinta);
  return {};
}

// ---------- o arquivo do estilo por cima ----------
const avisados = new Set();
function avisar(id, problema) {
  if (avisados.has(id + problema)) return;
  avisados.add(id + problema);
  console.error(`O arquivo do estilo "${id}": ${problema}. Este valor ficou de fora; vale o da fórmula.`);
}
const recusa = (lugar, nome, v) => {
  const sobra = lugar.tipo === 'sinalDoCab' && objeto(v) ? Object.keys(v).filter((k) => !DO_SINAL_DO_CAB.includes(k)) : [];
  return sobra.length ? `${nome} só aceita imagem, antes e depois, e veio com ${sobra.join(', ')}` : `${nome} não aceita ${mostrar(v)}`;
};
const mostrar = (v) => { try { return JSON.stringify(v)?.slice(0, 60) ?? String(v); } catch { return typeof v; } };

const TEM_COR = /#[0-9a-f]{3,8}\b|%23[0-9a-f]{3,8}\b|\b(rgb|hsl|oklch|oklab|color-mix|white|black)\b|\b(rgba|hsla)\(/i;
/** A mesma cor, um passo ao lado: serve para saber se um valor do arquivo sai dela. */
const aoLado = (c) => { const l = ler(c); return !l?.[3] ? c : comAlfa(tom(c, claridade(c) > 0.5 ? -0.04 : 0.04), l[3]); };
/** O estilo com todas as cores um passo ao lado. A do fundo fica, se foi ela que a pessoa mudou. */
function vizinho(S, fundoMudou, mexer) {
  const mover = (v) => (typeof v === 'string' ? (ler(v) ? mexer(v) : v) : Array.isArray(v) ? v.map(mover) : objeto(v) ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, mover(x)])) : v);
  const V = mover(S);
  if (fundoMudou) V.bg.color = S.bg.color;
  return V;
}
/** A mesma cor, puxada para outro tom. `avivar` e `legivel` levam cores de claridade vizinha ao mesmo lugar; de tom diferente, não. */
const noutroTom = (c) => { const l = ler(c); const g = matiz(c); return !l?.[3] ? c : comAlfa(misturar(c, viveza(c) > 0.04 && (g < 110 || g > 340) ? '#2f6fdb' : '#d9730d', 0.2), l[3]); };
const SO_COR = /(color|Color|muted|palette|\.bg|\.fg)$/;

function aplicarArquivo(id, S, ref, onde, { r: base, p }) {
  const contexto = (E, galho, b) => ({ S: E, n: onde.n, cor: sobre(branchColor(E, galho), b.area.fundo), faixa: onde.faixa, faixas: onde.faixas, base: b });
  const troca = receitaDoArquivo(id, contexto(S, onde.galho, structuredClone(base)));
  if (!troca) return base;
  let original; let soFundo; const vizinhas = new Map();
  const mudou = (caminho) => campo(S, caminho) !== campo(ref, caminho);
  // O valor ficou parado num campo que a pessoa mudou? Nesta ordem:
  //   1. diz outra coisa que no estilo sem ajuste: acompanhou, fica;
  //   2. a fórmula dá o mesmo valor com e sem o ajuste: o mapa não mostra ali o que a pessoa mudou (a paleta, num estilo de uma cor só), fica;
  //   3. só cores mudaram e o valor não tem cor (sem sombra, sem sinal): fica;
  //   4. mudou o que o lugar representa: sai, e vale a fórmula, com a escolha da pessoa;
  //   5. mudou só o que cerca o lugar: fica se vem de outra cor do mapa, como no mapa ela também fica; a cor escrita à mão, escolhida para
  //      a volta antiga, sai, menos a do bloco do cabeçalho, que tem chão próprio.
  // O fundo do mapa não passa pela 2: a cor escrita à mão foi escolhida para ele, mesmo onde a fórmula não o usa.
  const parado = (grupo, chave) => {
    const lugar = grupo === 'sinal' ? SINAL : LUGARES[grupo][chave];
    if (lugar.par && lido(LUGARES[grupo][lugar.par], troca[grupo][lugar.par]) !== undefined) return parado(grupo, lugar.par);
    const pegar = (t) => (grupo === 'sinal' ? t.sinal : t[grupo]?.[chave]);
    const v = pegar(troca); const daLetra = lugar.letra && mudou('text.color');
    let mexeu = [...lugar.de, ...lugar.volta].filter(mudou);
    if ((!mexeu.length && !daLetra) || lugar.combina?.(v, S)) return false;
    original ??= receitaDoArquivo(id, contexto(ref, onde.galhoDeRef, formula(ref, ref, onde.galhoDeRef).r)) || {};
    const valor = JSON.stringify(v);
    if (JSON.stringify(pegar(original)) !== valor) return false;
    const naFormula = (r, E) => VALE[`${grupo}.${chave}`]?.(r, E) ?? pegar(r);
    if (daLetra) {
      const seLe = (f) => contraste(sobre(S.text.color, sobre(f, base.area.fundo)), sobre(f, base.area.fundo)) >= 4.5;
      if (!seLe(v) && seLe(naFormula(base, S))) return true;
    }
    if (!lugar.sempre?.(v, ref) && mexeu.some((c) => c !== 'bg.color')) {
      soFundo ??= formula({ ...ref, bg: { ...ref.bg, color: S.bg.color } }, ref, onde.galhoDeRef).r;
      if (JSON.stringify(naFormula(base, S)) === JSON.stringify(naFormula(soFundo, ref))) mexeu = mexeu.filter((c) => c === 'bg.color');
    }
    if (!mexeu.length) return false;
    const semCorNenhuma = !TEM_COR.test(valor);
    if (semCorNenhuma && lugar.tipo !== 'cor' && mexeu.every((c) => SO_COR.test(c))) return false;
    if (mexeu.some((c) => lugar.de.includes(c) || (troca.cabecalho?.margem > 0 && lugar.doBloco?.includes(c)))) return true;
    if (semCorNenhuma || (lugar.noBloco && troca.cabecalho?.margem > 0)) return false;
    // Escrita à mão é a que fica igual com as cores mais claras ou escuras e também com elas noutro tom.
    return [aoLado, noutroTom].every((mexer) => {
      if (!vizinhas.has(mexer)) {
        const V = vizinho(S, mudou('bg.color'), mexer);
        vizinhas.set(mexer, receitaDoArquivo(id, { ...contexto(V, onde.galho, formula(V, ref, onde.galho).r), faixa: onde.faixa && mexer(onde.faixa), faixas: onde.faixas && Object.freeze(onde.faixas.map(mexer)) }) || {});
      }
      return JSON.stringify(pegar(vizinhas.get(mexer))) === valor;
    });
  };
  const r = structuredClone(base); const veio = new Set();
  for (const [grupo, valores] of Object.entries(troca)) {
    if (grupo === 'sinal' || valores === null || valores === undefined) continue;
    if (!LUGARES[grupo] || !objeto(valores)) { avisar(id, LUGARES[grupo] ? `"${grupo}" não é um grupo de valores` : `"${grupo}" não existe na receita`); continue; }
    for (const [chave, v] of Object.entries(valores)) {
      if (v === null || v === undefined) continue;
      const lugar = LUGARES[grupo][chave];
      const valor = lugar && lido(lugar, v);
      if (valor === undefined) { avisar(id, lugar ? recusa(lugar, `${grupo}.${chave}`, v) : `${grupo}.${chave} não existe na receita`); continue; }
      if (parado(grupo, chave)) continue;
      r[grupo][chave] = valor; veio.add(`${grupo}.${chave}`);
    }
  }
  const trocou = (caminho) => veio.has(caminho);
  // O texto do cabeçalho foi escolhido para o fundo dele: se o fundo do arquivo saiu, o texto sai junto.
  if (trocou('cabecalho.texto') && ler(troca.cabecalho.fundo) && !trocou('cabecalho.fundo')) r.cabecalho.texto = base.cabecalho.texto;
  if (trocou('cabecalho.raio') && !troca.cabecalho.margem) avisar(id, '"cabecalho.raio" só aparece com "cabecalho.margem"');
  // Letra trocada sem tamanho, altura ou peso: valem os da letra nova. Raio trocado sem contorno: os quatro cantos iguais.
  if (trocou('titulo.fonte')) {
    const [t, , a] = letra(r.titulo.fonte);
    for (const [k, v] of [['tamanho', t], ['altura', a], ['peso', pesoDe(r.titulo.fonte, Math.max(500, S.text.weight))]]) if (!trocou(`titulo.${k}`)) r.titulo[k] = v;
  }
  if (trocou('nome.fonte')) {
    for (const [k, v] of [['tamanho', letra(r.nome.fonte)[1]], ['peso', pesoDe(r.nome.fonte, Math.max(600, S.root.weight))]]) if (!trocou(`nome.${k}`)) r.nome[k] = v;
  }
  // O peso do arquivo fica quando a pessoa troca só a letra, no peso mais próximo que a letra nova tem.
  if (mudou('text.font') && trocou('titulo.peso')) r.titulo.peso = pesoDe(r.titulo.fonte, r.titulo.peso);
  if ((mudou('root.font') || mudou('text.font')) && trocou('nome.peso')) r.nome.peso = pesoDe(r.nome.fonte, r.nome.peso);
  if (trocou('cartao.raio') && !trocou('cartao.contorno')) r.cartao.contorno = null;
  // A transparência é resolvida aqui, sobre o que está atrás, para a conferência ler a cor que aparece.
  const { area, coluna, cabecalho: cab, cartao, lista } = r;
  area.fundo = sobre(area.fundo, '#ffffff'); coluna.fundo = sobre(coluna.fundo, area.fundo);
  if (cab.fundo) cab.fundo = ler(cab.fundo)[3] ? sobre(cab.fundo, coluna.fundo) : null;
  if (lista.cabecalho) lista.cabecalho = ler(lista.cabecalho)[3] ? sobre(lista.cabecalho, area.fundo) : null;
  cab.ajustado = mudou('bg.color') || mudou('root.bg');
  if (trocou('cabecalho.margem') && cab.margem && !cab.fundo && !cab.ajustado && !mudou('root.shape')) avisar(id, '"cabecalho.margem" só aparece com "cabecalho.fundo"');
  cartao.fundo = sobre(cartao.fundo, coluna.fundo); cartao.borda = sobre(cartao.borda, coluna.fundo);
  // No fundo e na paleta que a pessoa pôs, o que tem a mesma cor do que está atrás só existe pelo contorno: ele não pode sumir.
  if (mudou('bg.color') && coluna.espessura && distancia(coluna.fundo, area.fundo) < 0.025) coluna.borda = legivel(sobre(coluna.borda, coluna.fundo), [area.fundo], 1.2);
  if (cartao.espessura && distancia(cartao.fundo, coluna.fundo) < (mudou('palette') ? 0.035 : mudou('bg.color') ? 0.025 : 0)) cartao.borda = legivel(cartao.borda, [coluna.fundo], 1.2);
  if (lista.fundo) lista.fundo = sobre(lista.fundo, area.fundo);
  // O que sai de outro valor é refeito, menos o que o arquivo definiu.
  if (troca.sinal !== undefined && troca.sinal !== null && !sinalValido(troca.sinal)) avisar(id, '"sinal" tem um valor em formato errado');
  r.sinal = sinalValido(troca.sinal) && !parado('sinal') ? troca.sinal : null;
  for (const k of ['sombra', 'sombraMouse', 'folga']) if (!trocou(`cartao.${k}`)) cartao[k] = null;
  for (const k of ['fundo', 'borda', 'imagem', 'marca']) if (!trocou(`lista.${k}`)) lista[k] = null;
  if (!trocou('dados.tamanho')) r.dados.tamanho = null;
  // A caixa de caneta que a pessoa escolheu se desenha numa camada. Se o sinal do arquivo usa a mesma, ele passa para a que está livre.
  if (r.sinal && mudou('box.fill')) {
    const daCaixa = sinalDaFormula(S, derivar(structuredClone({ ...r, sinal: {} }), S, p), p);
    for (const [k, outra] of [['antes', 'depois'], ['depois', 'antes']]) {
      if (daCaixa[k] && r.sinal[k] && !daCaixa[outra]) r.sinal = { ...r.sinal, [k]: daCaixa[k], [outra]: r.sinal[outra] || r.sinal[k] };
    }
  }
  if (r.sinal?.tintas && ler(troca.cartao?.fundo)) r.sinal = noFundoNovo(r.sinal, sobre(troca.cartao.fundo, coluna.fundo), cartao.fundo);
  derivar(r, S, p);
  // O bloco dos nomes como sai de fábrica, para saber se o ajuste da pessoa o apagou.
  if (cab.ajustado && (cab.margem || lista.cabecalho)) {
    const f = aplicarArquivo(id, ref, ref, { ...onde, galho: onde.galhoDeRef }, formula(ref, ref, onde.galhoDeRef));
    cab.deFabrica = f.cabecalho.margem && f.cabecalho.fundo ? distancia(f.cabecalho.fundo, f.coluna.fundo) : null;
    lista.deFabrica = f.lista.cabecalho ? distancia(f.lista.cabecalho, f.area.fundo) : null;
  }
  // O mesmo na linha da Lista, a não ser que o estilo não queira contorno nela (a borda da cor do fundo).
  const linhaFundo = sobre(lista.fundo, area.fundo); const linhaBorda = sobre(lista.borda, linhaFundo);
  if (mudou('palette') && linhaBorda !== linhaFundo && distancia(linhaFundo, area.fundo) < 0.025) lista.borda = legivel(linhaBorda, [linhaFundo], 1.2);
  return r;
}

/**
 * As tintas de um sinal feito para o cartão `antigo`, no cartão `novo` que a pessoa escolheu. A cor que o desenho traz escrita continua ali; a
 * que era só a conta de um véu sobre o fundo antigo já não está em lugar nenhum: vale o mesmo passo, a partir do fundo novo.
 */
function noFundoNovo(sinal, antigo, novo) {
  if (distancia(antigo, novo) < 0.02) return sinal;
  const { tintas, ...resto } = sinal; const desenhos = JSON.stringify(resto);
  return { ...sinal, tintas: tintas.map((t) => (ler(t)[3] < 1 || usa(desenhos, t) ? t : tom(novo, claridade(t) - claridade(antigo)))) };
}

// ---------- a leitura conferida e as variáveis ----------
/** As camadas de um fundo de CSS, separadas nas vírgulas de fora dos parênteses. */
const camadasDe = (imagem) => { const saida = ['']; let fundo = 0; for (const c of imagem || '') { if (c === '(') fundo++; if (c === ')') fundo--; if (c === ',' && !fundo) saida.push(''); else saida[saida.length - 1] += c; } return saida.map((c) => c.trim()).filter(Boolean); };
/** As cores que um degradê de ponta a ponta deixa atrás do texto, sobre `fundo`. Fio, risco e desenho em SVG ficam num canto e não contam. */
const coresDoDegrade = (imagem, fundo) => camadasDe(imagem).filter((c) => /^(linear|radial|conic)-gradient\([^/]*\)$/.test(c)).flatMap((c) => c.match(/#[0-9a-f]{3,8}\b|(?:rgba?|hsla?|oklch)\([^)]*\)/gi) || []).filter((c) => ler(c)?.[3] > 0).map((c) => sobre(c, fundo));
/** A imagem sem o que ela tem no pé: no campo do novo cartão e na linha arquivada, um risco ali viraria uma segunda borda. */
const noPe = (c) => { const t = c.replace(/url\("[^"]*"\)/g, ''); return /\bbottom\b|\s100%\s*\//.test(t) || /^linear-gradient\((0deg|to top),.*transparent( [\d.]+px)?\)/.test(t); };
const semPe = (imagem) => camadasDe(imagem).filter((c) => !noPe(c)).join() || 'none';
/** A imagem da linha arquivada, que já tem o seu contorno tracejado: sem o risco do pé e sem o contorno ou a sombra desenhados em pedaços, que têm um deles na direita. */
const naArquivada = (imagem) => (camadasDe(imagem).some((c) => / 100% [^/\s]+\//.test(c.replace(/url\("[^"]*"\)/g, ' '))) ? 'none' : semPe(imagem));
/** O bloco se destaca do que está atrás ao menos tanto quanto de fábrica. */
const comoDeFabrica = (bloco, atras, deFabrica) => deFabrica >= 0.03 && distancia(bloco, atras) >= deFabrica * 0.9;
const camada = (k, c) => ({
  [`--q-${k}`]: c ? '""' : 'none', [`--q-${k}-margem`]: c?.margem || '0', [`--q-${k}-largura`]: c?.largura || 'auto', [`--q-${k}-altura`]: c?.altura || 'auto',
  [`--q-${k}-fundo`]: c?.fundo || 'none', [`--q-${k}-borda`]: c?.borda || '0', [`--q-${k}-raio`]: c?.raio || '0', [`--q-${k}-giro`]: c?.giro || 'none',
  [`--q-${k}-sombra`]: c?.sombra || 'none', [`--q-${k}-recorte`]: c?.recorte || 'none', [`--q-${k}-ordem`]: c?.naFrente ? '1' : '-1',
});
const vira = (k, c, some = contornoSolto(c)) => ({ [`--q-${k}-vira`]: c?.alterna ? '-1 1' : 'none', [`--q-${k}-foco`]: some ? 'hidden' : 'visible' });
// Na recolhida, só o contorno solto feito de borda e a sombra, que acompanham qualquer largura. O desenhado foi traçado para a coluna aberta: espremido em 36 px, vira uma caixa torta.
const estreita = (k, c) => ({ [`--q-${k}-recolhida`]: (contornoSolto(c) && c.borda && !c.fundo) || soSombra(c) ? '""' : 'none' });
// Um contorno que dá a volta no cartão por fora do limite dele. No foco ele sai, para não cruzar o anel; fita e rabicho têm medida própria e ficam.
const contornoSolto = (c) => !!c && !c.largura && !c.altura && /(^|\s)-\d/.test(c.margem || '');
/** Uma camada só de sombra, rente ao bloco: acompanha qualquer largura. */
const soSombra = (c) => !!c?.sombra && !c.fundo && !c.borda && !c.largura && !c.altura && /^0(px)?(\s+0(px)?)*$/.test(c.margem || '0');
/** A sombra da coluna no tamanho da prévia: as mesmas cores, com as medidas a 60%. */
const emMiniatura = (sombra) => sombra.replace(/(-?\d*\.?\d+)px/g, (_, v) => `${Math.round(v * 6) / 10}px`);
const PONTAS = {
  dot: (c) => [`radial-gradient(circle closest-side,${c} 90%,transparent)`, 6],
  arrow: (c) => [`url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><path d="M0 0 8 4 0 8Z" fill="${c}"/></svg>`)}")`, 8],
};
const ehEscura = (c) => contraste(c, '#ffffff') > contraste(c, '#18181b');

/**
 * A cor do item com o mouse em cima: a primeira das pedidas em que tudo o que ele leva ainda se lê, sem mexer em cor nenhuma. A que não
 * serve inteira serve em parte, enquanto ainda se vê. Nenhuma serve: `null`.
 */
function comMouse(parado, pedidas, seLe, seVe) {
  for (const pedida of pedidas) {
    if (pedida === parado) return parado;
    for (const parte of [1, 0.75, 0.5, 0.3]) {
      const m = parte === 1 ? pedida : misturar(parado, pedida, parte);
      if (!seVe(m)) break;
      if (seLe(m)) return m;
    }
  }
  return null;
}
/** O texto que se lê também no fundo de passagem (mouse em cima, coluna acesa). Só muda se já não se lia, e se uma cor serve a todos. */
function tambemEm(passagens, fundos, corEm) {
  const c = corEm(fundos);
  if (passagens.every((f) => contraste(c, f) >= 4.5)) return c;
  const outra = corEm([...fundos, ...passagens]);
  return fundos.every((f) => contraste(outra, f) >= 4.5) ? outra : c;
}
const longeDe = (texto) => (ehEscura(texto) ? '#ffffff' : '#000000');
/** A cor `t` aparece neste desenho? Nas imagens em SVG ela vem codificada. */
const usa = (desenho, t) => !!desenho && [t, encodeURIComponent(t)].some((x) => desenho.includes(x));
/** A malha ou a pauta do cartão, 18 px mais baixa: a altura da linha da origem, para continuar casada com o título. */
const aPartirDaOrigem = (imagem) => (imagem || 'none').replace(/( |^|\))(-?\d+(?:px)?) (-?\d+)(?:px)?(\/\d+(?:\.\d+)?px \d+(?:\.\d+)?px)(?! no-repeat)/g, (_, a, x, y, t) => `${a}${x} ${Number(y) + 18}px${t}`);
/** Todas as cores de uma sombra, trocadas uma a uma. */
const pintarSombra = (sombra, nova) => sombra.replace(/#[0-9a-f]{3,8}\b|(?:rgba?|hsla?|oklch)\([^)]*\)/gi, nova);
/** O prazo vencido, "Bloqueado" e o limite: vermelho, no tom que se lê ali. */
const vermelhoEm = (fs) => (ehEscura(fs[0]) ? avivar('#ff6b6b', fs, LEITURA) : legivel('#b42318', fs, LEITURA));
/** Vermelho que ainda parece vermelho: nem quase branco, nem vinho quase preto. */
const pareceVermelho = (c) => viveza(c) >= 0.066 && claridade(c) >= 0.39;
/**
 * O alerta e a placa que vai atrás dele: a que o estilo pediu ou, onde o vermelho deixaria de parecer vermelho, uma da própria cor, clara
 * no cartão claro e só um pouco mais escura no escuro. `irmas` são os cartões das outras colunas: se um precisa dela, todos levam.
 */
function alertaEm(fundos, pedida, irmas) {
  const f = fundos[0]; const c = vermelhoEm(fundos);
  if (pedida && ler(pedida)[3]) { const placa = sobre(pedida, f); if (distancia(placa, f) >= 0.03) return { cor: vermelhoEm([placa]), placa }; }
  if (pareceVermelho(c) && !irmas?.some((i) => !pareceVermelho(vermelhoEm([i])))) return { cor: c, placa: 'transparent' };
  let placa = misturar(f, '#ffffff', 0.88);
  if (ehEscura(f)) for (let q = 0.2; q < 0.8; q += 0.05) { placa = misturar(f, '#000000', q); if (viveza(vermelhoEm([placa])) >= 0.12) break; }
  return { cor: vermelhoEm([placa]), placa };
}
/** Uma cor um pouco mais perto de `alvo`, até o olho notar a diferença: em fundo preto o mesmo passo quase não muda nada. */
function passoAte(cor, alvo, parte, minimo) {
  let c = misturar(cor, alvo, parte);
  for (let q = parte; q < 0.6 && contraste(c, cor) < minimo; q += 0.02) c = misturar(cor, alvo, q);
  return c;
}

function variaveis(r, S, p, faixa) {
  const { area, coluna, cabecalho: cab, nome, cartao, titulo, dados, lista, sinal } = r;
  const fc = coluna.fundo; const cheio = !!cab.fundo && (distancia(cab.fundo, fc) > 0.02 || (cab.ajustado && cab.margem > 0)); const fcab = cheio ? cab.fundo : fc;
  const tintas = (sinal.tintas || []).map((t) => sobre(t, cartao.fundo));
  const fundos = [cartao.fundo, ...tintas];
  // O marca-texto passa só atrás do título: os dados, a etiqueta e o alerta não pagam por ele.
  const deTras = [sinal.imagem, sinal.antes?.fundo, sinal.depois?.fundo];
  const soNoTitulo = (sinal.tintas || []).map((t) => !!sinal.marca && (usa(sinal.marca, t) || !deTras.some(Boolean)) && !deTras.some((d) => usa(d, t)));
  const fundosDosDados = [cartao.fundo, ...tintas.filter((_, i) => !soNoTitulo[i])];
  const escuro = ehEscura(cartao.fundo);
  const legivelEm = (c, fs) => legivel(sobre(c, fs[0]), fs, LEITURA);
  // A mancha fraca, que passa atrás de tudo, não tira a leitura do cartão: onde nenhuma cor serve aos dois, vale a do cartão.
  const noChao = (corEm, fs) => { const c = corEm(fs); return contraste(c, fs[0]) >= 4.5 || soNoTitulo.some(Boolean) ? c : corEm([fs[0]]); };
  const corTitulo = noChao((fs) => legivelEm(titulo.cor, fs), fundos);
  // O secundário do mapa vale se dá para ler; senão, 70% da cor do texto.
  const segundo = (pedida, tinta, fs) => (contraste(pedida, fs[0]) >= LEITURA ? legivel(pedida, fs, LEITURA) : legivel(misturar(tinta, fs[0], 0.28), fs, LEITURA));
  const corDados = noChao((fs) => segundo(sobre(dados.cor || S.text.muted, cartao.fundo), corTitulo, fs), fundosDosDados);
  // A etiqueta é um véu da cor do texto: deixa passar a mancha, o papel e o giz. A leitura é conferida sobre tudo o que passa atrás.
  // Em cartão de cor média, o véu que vai para o lado do texto o deixaria sem leitura, e a letra viraria clara só ali: o véu vai para o outro lado.
  // A etiqueta do estilo que tem fundo e não aparece (cartão que a pessoa pôs em preto) volta ao véu.
  const doEstilo = dados.etiqueta && (!ler(dados.etiqueta)[3] || contraste(sobre(dados.etiqueta, cartao.fundo), cartao.fundo) >= 1.02) ? dados.etiqueta : null;
  const veu = doEstilo || (p.cru ? 'transparent' : comAlfa(corTitulo, escuro ? 0.1 : 0.07));
  const contraOTexto = fundosDosDados.some((f) => { const e = sobre(veu, f); return contraste(e, f) < 1.5 && contraste(corTitulo, e) < LEITURA; });
  // Em cartão quase branco (ou quase preto), o véu contrário não se vê: aí vale o do lado do texto, e a letra da etiqueta ganha força.
  const contrario = comAlfa(longeDe(corTitulo), 0.14);
  const etiqueta = !contraOTexto ? veu : contraste(sobre(contrario, cartao.fundo), cartao.fundo) >= 1.05 ? contrario : comAlfa(corTitulo, 0.07);
  const sobEtiqueta = fundosDosDados.map((f) => sobre(etiqueta, f));
  const etiquetaTexto = legivel(sobre(dados.etiquetaTexto || corDados, sobEtiqueta[0]), sobEtiqueta, LEITURA);
  // No concluído, a etiqueta perde metade do fundo.
  const etiquetaFeita = comAlfa(etiqueta, Math.round(ler(etiqueta)[3] * 55) / 100);
  // O cartão que pesa pela cor, do fundo ou da mancha, concluído vai para a cor da coluna: fica 55% dele. Em coluna escura ou de cor viva, a
  // mistura sujaria o tom, e ficam 78%. E só vai até onde tudo o que ele leva ainda se lê.
  const daMancha = tintas.filter((_, i) => !soNoTitulo[i]);
  const pesaPelaCor = viveza(cartao.fundo) >= 0.04 && distancia(cartao.fundo, fc) >= 0.06;
  const pesaPelaMancha = daMancha.some((t) => viveza(t) >= 0.04);
  const alertaDoCartao = alertaEm(fundosDosDados, dados.alerta, p.irmas?.includes(cartao.fundo) ? p.irmas : null);
  let fica = cartao.concluido ?? (!pesaPelaCor && !pesaPelaMancha ? 1 : ehEscura(fc) || viveza(fc) > 0.07 ? 0.78 : 0.55);
  const concluidos = (parte) => fundosDosDados.map((f) => misturar(f, fc, 1 - parte));
  // A letra da etiqueta concluída, que não passa da dos dados nem fica mais forte que a cheia; com o mouse, o cartão volta à cor inteira.
  const letraFeita = legivel(contraste(corDados, cartao.fundo) < contraste(etiquetaTexto, cartao.fundo) ? corDados : etiquetaTexto, fundosDosDados.map((f) => sobre(etiquetaFeita, f)), LEITURA);
  const seLeem = (parte) => concluidos(parte).every((f) => contraste(letraFeita, sobre(etiquetaFeita, f)) >= 4.5 && contraste(corDados, f) >= 4.5 && (alertaDoCartao.placa !== 'transparent' || contraste(alertaDoCartao.cor, f) >= 4.5));
  while (fica < 1 && !seLeem(fica)) fica = Math.min(1, fica + 0.05);
  // A mancha feita numa camada enfraquece sozinha, e o papel dela fica como está.
  const cartaoFeito = cartao.concluido !== null || pesaPelaCor || sinal.imagem ? concluidos(fica)[0] : cartao.fundo;
  // O título concluído tem a cor dos dados, lida também sobre a marca já enfraquecida.
  const marcasFeitas = (f) => tintas.filter((_, i) => soNoTitulo[i]).map((t) => misturar(t, f, 0.55));
  const tituloFeito = legivel(corDados, [...concluidos(fica), ...fundosDosDados, ...marcasFeitas(cartao.fundo)], 4.5);
  // Com o mouse, o cartão claro leva um pouco da cor do galho; o de cor cheia clareia; o escuro clareia. Papel branco de traço preto não muda:
  // qualquer passo daria cinza. Tudo o que está escrito nele se lê também ali.
  const textos = [corTitulo, corDados, tituloFeito, ...(alertaDoCartao.placa === 'transparent' ? [alertaDoCartao.cor] : [])];
  const seLeCom = (m) => textos.every((c) => contraste(c, m) >= 4.5) && contraste(etiquetaTexto, sobre(etiqueta, m)) >= 4.5 && contraste(letraFeita, sobre(etiquetaFeita, m)) >= 4.5;
  const cartaoCheio = viveza(cartao.fundo) >= 0.05;
  const passo = escuro ? misturar(cartao.fundo, corTitulo, 0.06) : cartaoCheio ? tom(cartao.fundo, 0.02, 0.95) : misturar(cartao.fundo, p.tingir, 0.07);
  const fundoMouse = p.cru && !cartao.fundoMouse ? cartao.fundo
    : comMouse(cartao.fundo, [cartao.fundoMouse ? sobre(cartao.fundoMouse, fc) : passo, misturar(cartao.fundo, longeDe(corTitulo), 0.06)], seLeCom, (m) => distancia(m, cartao.fundo) >= 0.012) ?? cartao.fundo;
  const tintaArea = legivelEm(S.text.color, [area.fundo]);
  // O texto do mapa que não se lê na coluna vai com folga para o outro lado: no limite da leitura, o nome sairia apagado.
  const tintaColuna = contraste(sobre(S.text.color, fc), fc) < 3 ? legivel(sobre(S.text.color, fc), [fc], 8) : legivelEm(S.text.color, [fc]);
  // A cor da ideia central que some no fundo que a pessoa escolheu dá lugar à do texto: levada só até aparecer, o nome ficaria mais fraco que os títulos.
  const doNome = (c) => (contraste(sobre(c, fc), fc) < 3 ? tintaColuna : sobre(c, fc));
  // A coluna que recebe o cartão arrastado acende, e o que se escreve direto nela se lê também aí.
  const foco = (f) => legivel(ehEscura(f) ? '#a5d8ff' : '#1747b0', [f], MARCA);
  // A coluna que tem cor acende e muda com o mouse na própria cor; a preta de letra viva, na da letra: o azul do foco as acinzentaria.
  const pardo = !ehEscura(fc) && viveza(fc) >= 0.06 && matiz(fc) > 40 && matiz(fc) < 95; // pardo e cortiça, mais vivos, puxariam para o tijolo
  const areia = !ehEscura(fc) && viveza(fc) >= 0.01 && matiz(fc) > 40 && matiz(fc) < 115;
  const daColuna = viveza(fc) >= 0.018 || areia ? tom(fc, ehEscura(fc) ? 0.3 : -0.3, pardo ? 1.1 : 2.2) : null;
  const mouseDaColuna = (nome) => comAlfa(daColuna || nome, daColuna ? 0.14 : 0.08);
  const nomeSo = legivelEm(doNome(coluna.texto), [fc]);
  const acesa = p.cru ? 'transparent' : daColuna || (ehEscura(fc) && viveza(nomeSo) >= 0.05) ? mouseDaColuna(nomeSo) : comAlfa(foco(fc), 0.08);
  const aceso = p.cru ? [fc] : [mouseDaColuna(nomeSo), acesa].map((c) => sobre(c, fc));
  const naColuna = (corEm) => tambemEm(aceso, [fc], corEm);
  const corNome = naColuna((fs) => legivelEm(doNome(coluna.texto), fs));
  const corColuna = naColuna((fs) => segundo(sobre(coluna.secundario, fc), tintaColuna, fs));
  const corArea = segundo(sobre(area.texto, area.fundo), tintaArea, [area.fundo]);
  const fundosDoCab = cheio ? [fcab, ...coresDoDegrade(cab.sinal.imagem, fcab)] : [fcab];
  // Onde nenhuma cor serve ao bloco e à imagem dele, vale a do bloco.
  const noBloco = (corEm, fs) => { const c = corEm(fs); return contraste(c, fs[0]) >= 4.5 ? c : corEm([fs[0]]); };
  const corCab = cheio ? noBloco((fs) => legivelEm(cab.texto, fs), fundosDoCab) : naColuna((fs) => legivelEm(doNome(cab.texto), fs));
  // Em coluna de cor média, o véu que vai para o lado do texto o apagaria: aí ele vai para o outro lado.
  const veuDaColuna = (veu) => (veu === 'transparent' || [corNome, corColuna, ...(cheio ? [] : [corCab])].every((c) => contraste(c, sobre(veu, fc)) >= 4.5) ? veu : comAlfa(longeDe(corNome), 0.12));
  const linhaCor = sobre(cab.linha, fcab);
  // Em cartão escuro da mesma família de cor (azul sobre azul), o sinal só se destaca pela claridade: aí ele pede a do texto.
  const mesmaCor = (c) => { const d = Math.abs(matiz(c) - matiz(cartao.fundo)); return escuro && viveza(cartao.fundo) > 0.04 && Math.min(d, 360 - d) < 40; };
  const sinalDe = (c) => (escuro ? avivar : legivel)(c, fundosDosDados, mesmaCor(c) ? LEITURA : MARCA);
  // A prioridade guarda a cor original. No cartão claro e colorido, onde ela perderia força, ganha miolo e anel brancos.
  const colorido = !escuro && fundosDosDados.some((f) => viveza(f) > 0.05);
  const prioridade = (c) => (colorido ? c : sinalDe(c));
  // Quem informa é a sigla: se o estilo pediu o par e ela se lê dentro dele, o círculo pode ser discreto.
  const pedidoDoCirculo = sobre(dados.circulo || corTitulo, cartao.fundo);
  const siglaSeLe = !!dados.circulo && !!dados.circuloTexto && contraste(sobre(dados.circuloTexto, pedidoDoCirculo), pedidoDoCirculo) >= 4.5;
  const circulo = legivel(pedidoDoCirculo, fundosDosDados, siglaSeLe ? 1.5 : MARCA);
  const circuloTexto = legivelEm(dados.circuloTexto || cartao.fundo, [circulo]);
  // No concluído, o círculo vai para a cor do cartão até onde a sigla ainda se lê.
  let circuloFeito = circulo;
  for (let k = 1; k <= 12; k++) { const c = misturar(circulo, cartao.fundo, k * 0.04); if (contraste(circuloTexto, c) < LEITURA) break; circuloFeito = c; }
  // "Adicionar" tem a cor pedida para ele ou, sem pedido, repete o círculo do responsável, conferido sobre a coluna, onde ele fica. O
  // círculo que não aparece ali é o de um cartão muito diferente da coluna: levado só até aparecer, viraria um cinza de botão desligado.
  const botao = legivel(dados.botao ? sobre(dados.botao, fc) : contraste(circulo, fc) >= 3 ? circulo : corNome, [fc], MARCA);
  // O mouse leva o botão um pouco para a cor da coluna. Em cor média nenhum texto lê sobre os dois tons: aí ele vai para longe do texto.
  const pedido = sobre((dados.botao ? dados.botaoTexto : dados.botaoTexto || (botao === circulo && dados.circuloTexto)) || (botao === circulo ? cartao.fundo : fc), botao);
  const paraColuna = misturar(botao, fc, 0.12);
  const serve = (t, m) => contraste(t, botao) >= 4.5 && contraste(t, m) >= 4.5 && contraste(m, fc) >= 3;
  let botaoTexto = legivel(pedido, [botao, paraColuna], LEITURA);
  if (!serve(botaoTexto, paraColuna)) botaoTexto = legivel(pedido, [botao], LEITURA);
  const botaoMouse = [paraColuna, misturar(botao, longeDe(botaoTexto), 0.12)].find((m) => serve(botaoTexto, m)) ?? botao;
  const traco = cartao.traco;
  const raio = limitar(cartao.raio, 9, 22);
  const contornos = cartao.contorno || [`${raio}px`];
  // O contorno de cor viva ganha força na própria cor: com a do texto por cima, ele sujaria.
  const bordaMouse = viveza(cartao.borda) >= 0.05 ? tom(cartao.borda, escuro ? 0.05 : -0.07, 1.1) : misturar(cartao.borda, corTitulo, 0.25);
  const folga = [0, 1].map((i) => Math.max(cartao.folga[i], sinal.folga?.[i] || 0));
  // O cabeçalho em bloco: em cima sobra o mesmo que dos lados, sem contar o contorno da coluna. Quem separa é o bloco, então a
  // divisória e a ponta saem. Sem fundo próprio não há bloco.
  const bloco = cheio && cab.margem > 0;
  // Com o fundo ou a ideia central da pessoa, o bloco pode ficar perto da cor da coluna, ou igual a ela: um fio de 1 px o separa.
  const fioDoBloco = bloco && cab.ajustado && contraste(fcab, fc) < 3 && !comoDeFabrica(fcab, fc, cab.deFabrica) ? `inset 0 0 0 1px ${legivel(fcab, [fc], MARCA)}` : 'none';
  const alto = bloco ? Math.max(2, cab.margem - 1) : 0;
  const e = cab.espessura;
  // Renomear: no cabeçalho de cor viva, o campo é um tom claro dela; no resto, é o cartão. Do sinal do cabeçalho só sai o que cruzaria o campo.
  const campoDoBloco = cheio && !escuro && viveza(fcab) >= 0.05 ? misturar(fcab, '#ffffff', 0.86) : null;
  const campoTexto = campoDoBloco ? legivelEm(ehEscura(fcab) ? fcab : corCab, [campoDoBloco]) : corTitulo;
  const foraDoCab = (c) => { const m = (c.margem || '').split(' '); return !!c.altura && [m[0], m[2] ?? m[0]].some((v) => parseFloat(v) <= -parseFloat(c.altura)); };
  const aoRenomear = (c) => (!c || soSombra(c) || foraDoCab(c) || (bloco && !contornoSolto(c)) ? 'visible' : 'hidden');
  // O campo para a 4 px do pé: fios mais altos que isso ficariam com as pontas de fora, dos dois lados dele.
  const fiosAltos = [...(cab.sinal.imagem || '').matchAll(/ bottom (\d+)px\/calc\(100%[^/]*? (\d+)px no-repeat/g)].some(([, y, h]) => +y + +h > 4);
  const linha = cab.traco === 'dashed' ? `repeating-linear-gradient(90deg,${linhaCor} 0 6px,transparent 6px 10px)`
    : cab.traco === 'dotted' ? `repeating-linear-gradient(90deg,${linhaCor} 0 2px,transparent 2px 5px)` : `linear-gradient(to top,${linhaCor} ${e}px,transparent ${e}px)`;
  const [ponta, lado] = (!bloco && e >= 0.5 && PONTAS[cab.ponta]?.(linhaCor)) || ['none', 6];
  const mini = Math.min(1.5, cartao.espessura);
  const miniLado = Math.max(1, Math.round(cab.margem / 3));
  // Na prévia, o sublinhado do título vai no pé do cartãozinho, solto do risco que faz as vezes do texto.
  const miniLinha = sinal.linha && `linear-gradient(${sinal.linha.replace(/^\S+\s+\S+\s+/, '')} 0 0) center bottom/calc(100% - 6px) 1px no-repeat`;
  // O tracejado da coluna vazia nunca pesa mais que o contorno dos cartões. Cartão sem contorno que se veja: um fio discreto.
  const pesoDoCartao = cartao.espessura ? contraste(cartao.borda, fc) : 1;
  const daVazia = viveza(fc) >= 0.018 ? tom(fc, ehEscura(fc) ? 0.3 : -0.3, 2.2) : corNome; // em coluna de cor, da cor dela
  let vazia = misturar(fc, daVazia, daVazia === corNome ? 0.2 : 0.4);
  if (pesoDoCartao > 1.6) vazia = misturar(fc, cartao.borda, 0.6);
  else if (pesoDoCartao >= 1.2) for (let parte = 0.18; parte > 0 && contraste(vazia, fc) > pesoDoCartao; parte -= 0.02) vazia = misturar(fc, daVazia, parte);
  vazia = legivel(p.cru ? misturar(fc, cartao.borda, 0.55) : vazia, [fc], 1.18); // em fundo preto, a mistura some
  // a linha da Lista tem fundo próprio, então a leitura dela também
  const comTinta = lista.imagem !== 'none' || lista.marca !== 'none';
  const naLinhaDe = (f) => [f, ...(comTinta ? tintas : [])];
  // Num fundo de cor média, a mancha e a linha podem pedir letras opostas: aí a linha fica com o fundo do cartão, onde a mancha já se lê.
  if (comTinta && contraste(legivelEm(corTitulo, naLinhaDe(lista.fundo)), lista.fundo) < 4.5) {
    if (sobre(lista.borda, lista.fundo) === lista.fundo) lista.borda = cartao.fundo;
    lista.fundo = cartao.fundo;
  }
  const naLinha = naLinhaDe(lista.fundo);
  // A cor que a imagem da Lista deixa atrás dos dados é a que o estilo diz; sem ela, só se sabe da mancha do cartão.
  const tintaDaLinha = lista.tinta ? sobre(lista.tinta, lista.fundo) : null;
  const nosDadosDaLinha = [lista.fundo, ...(tintaDaLinha ? [tintaDaLinha] : lista.imagem !== 'none' ? daMancha : [])];
  const linhaBorda = sobre(lista.borda, lista.fundo);
  // Com o mouse, o fundo da linha muda um pouco e o contorno escurece. Linha sem contorno à vista (régua, traço de caneta) não ganha um: brigaria
  // com o desenho, e o fundo muda um pouco mais. No papel branco de traço preto, que não tem meio-tom, o sinal é o anel.
  const semContorno = contraste(linhaBorda, lista.fundo) < 1.05;
  const tituloNaLinha = legivelEm(corTitulo, naLinha);
  // Na linha escura o olho distingue menos os tons: o passo cresce.
  const parte = (semContorno ? 0.06 : 0.04) * (ehEscura(lista.fundo) ? 1.5 : 1);
  // Linha que tem cor muda na própria cor, e não para o cinza: a do contorno ou, sem ele, a do fundo.
  const linhaEscura = ehEscura(lista.fundo);
  const corDaLinha = !semContorno && viveza(linhaBorda) >= 0.03 ? linhaBorda : null;
  const fundoVivo = viveza(lista.fundo) >= 0.03;
  const naPropriaCor = corDaLinha ? [passoAte(lista.fundo, corDaLinha, 0.1, 1.07)] : fundoVivo ? [tom(lista.fundo, (linhaEscura ? 1 : -1) * (semContorno ? 0.045 : 0.03), 1.2)] : [];
  // O que se lê na linha parada fica como está: é o fundo do mouse que vai só até onde tudo ainda se lê.
  const alertaDaLinha = alertaEm(nosDadosDaLinha, dados.alerta);
  const dadosEm = (fs) => segundo(sobre(corDados, lista.fundo), tituloNaLinha, fs);
  const feitoEm = (c, f) => legivel(c, [f, ...(lista.marca !== 'none' ? marcasFeitas(f) : [])], 4.5);
  const seLeNaLinha = (m) => [tituloNaLinha, dadosEm(nosDadosDaLinha), feitoEm(dadosEm(nosDadosDaLinha), lista.fundo), ...(alertaDaLinha.placa === 'transparent' ? [alertaDaLinha.cor] : [])].every((c) => contraste(c, m) >= 4.5);
  const pedidasNaLinha = [lista.fundoMouse ? sobre(lista.fundoMouse, lista.fundo) : lista.fundo === cartao.fundo && fundoMouse !== cartao.fundo && fundoMouse, ...naPropriaCor, passoAte(lista.fundo, tituloNaLinha, parte, 1.08), passoAte(lista.fundo, longeDe(tituloNaLinha), parte, 1.08)].filter(Boolean);
  // O bloco da linha não pode se perder na página: o fundo de passagem não chega à cor dela.
  const solta = distancia(lista.fundo, area.fundo) >= 0.02;
  const seVeNaLinha = (m) => contraste(m, lista.fundo) >= 1.05 && (!solta || distancia(m, area.fundo) >= 0.018);
  const linhaMouse = p.cru && !lista.fundoMouse ? lista.fundo : comMouse(lista.fundo, pedidasNaLinha, seLeNaLinha, seVeNaLinha) ?? lista.fundo;
  const linhaParada = linhaMouse === lista.fundo; // nenhum fundo de passagem serve: o sinal é o contorno
  const naLista = (corEm, fs = naLinha) => tambemEm([linhaMouse], fs, corEm);
  const forte = !corDaLinha && !fundoVivo ? misturar(linhaBorda, tituloNaLinha, 0.25) : !linhaEscura ? tom(linhaBorda, -0.09, corDaLinha ? 1.15 : 1.8)
    : cartao.espessura && viveza(cartao.borda) >= 0.03 && distancia(cartao.borda, linhaBorda) > 0.05 ? misturar(linhaBorda, cartao.borda, 0.5) : tom(linhaBorda, 0.06);
  const linhaBordaMouse = semContorno && (p.cru || !linhaParada) ? 'transparent' : forte; // sem contorno à vista, é o próprio fundo que vai até a beira, parado ou com o mouse
  const linhaTitulo = naLista((fs) => legivelEm(corTitulo, fs));
  // A bolinha que some na linha muda inteira para um tom da própria cor que se vê ali: um anel em 8 px a deixaria quadradinha ou colada no nome. Em linha de cor viva, a que se vê leva um fio claro.
  const atrasDaBolinha = tintaDaLinha || lista.fundo;
  const some = !!faixa && contraste(faixa, atrasDaBolinha) < 3;
  const anelClaro = !some && !ehEscura(lista.fundo) && viveza(lista.fundo) > 0.1;
  const anel = some ? (ehEscura(lista.fundo) ? avivar : legivel)(faixa, [atrasDaBolinha], MARCA) : anelClaro ? 'rgba(255,255,255,.75)' : null;
  // A linha concluída recua como o cartão, mas não fica mais apagada que o fio neutro das linhas sem contorno.
  const fio = misturar(lista.fundo, linhaTitulo, 0.14); const meia = misturar(lista.fundo, linhaBorda, 0.5);
  // Contorno da cor da mancha: os dois enfraquecem juntos, senão ele só apareceria na linha concluída.
  const comMancha = lista.imagem !== 'none' && tintas.length > 0 && !!corDaLinha;
  // O contorno de cor guarda a cor: leva mais dela, em vez de virar cinza. No papel branco de traço preto, só onde a linha tem desenho: a barra
  // recuada ficaria em dois tons dentro do contorno inteiro.
  let colorida = meia; const pesoDoFio = contraste(fio, lista.fundo);
  for (let q = 0.5; corDaLinha && q <= 1 && contraste(colorida, lista.fundo) < pesoDoFio; q += 0.05) colorida = misturar(lista.fundo, linhaBorda, q);
  const linhaFeita = comMancha ? meia : p.cru ? (lista.imagem === 'none' ? linhaBorda : sobre(comAlfa(linhaBorda, 0.5), lista.fundo))
    : contraste(linhaBorda, lista.fundo) <= pesoDoFio ? linhaBorda : corDaLinha ? colorida : contraste(meia, lista.fundo) < pesoDoFio ? fio : meia;
  // A linha cheia de cor perde parte dela, como o cartão concluído, até onde tudo ainda se lê.
  let linhaFeitaFundo = lista.fundo;
  if (viveza(lista.fundo) >= 0.018 && distancia(lista.fundo, area.fundo) >= 0.02) {
    const c = dadosEm(nosDadosDaLinha); const lidos = [c, feitoEm(c, lista.fundo)];
    for (let q = ehEscura(area.fundo) || viveza(area.fundo) > 0.07 ? 0.78 : 0.55; q < 1; q += 0.05) { const f = misturar(area.fundo, lista.fundo, q); if (lidos.every((x) => contraste(x, f) >= 4.5)) { linhaFeitaFundo = f; break; } }
  }
  const linhaFeitaMouse = linhaFeitaFundo === lista.fundo ? linhaMouse : misturar(linhaFeitaFundo, linhaMouse, 0.5);
  // O contorno da concluída, com o mouse, nunca pesa mais que o da aberta.
  const meioContorno = misturar(linhaFeita, linhaBordaMouse, 0.5);
  const contornoFeitoMouse = contraste(sobre(meioContorno, linhaMouse), linhaMouse) > contraste(sobre(linhaBordaMouse, linhaMouse), linhaMouse) ? linhaBordaMouse : meioContorno;
  // A marca e o desenho do concluído: os mesmos, sob um véu da cor do fundo.
  const marcaFeita = (marca, f, veu = 0.55) => (marca && marca !== 'none' ? `linear-gradient(${comAlfa(f, veu)} 0 0),${marca}` : 'none');
  // O papel branco de traço preto recua sem virar cinza: a sombra dura vai a meio caminho; sem sombra, o traço afina.
  const afina = p.cru && cartao.sombra === 'none' && cartao.espessura > 1;
  const bordaFeita = p.cru ? cartao.borda : legivel(misturar(cartaoFeito, cartao.borda, 0.5), [cartaoFeito], Math.min(1.12, contraste(cartao.borda, cartao.fundo)));
  // O rabicho do balão é parte do contorno: recua com ele, na cor e na espessura.
  const comRabicho = cartao.espessura > 0 && sinal.antes?.fundo === balao(cartao.borda, cartao.fundo, cartao.espessura).antes.fundo;
  // Onde o contorno engrossa com o mouse por um anel de sombra, o rabicho engrossa o mesmo.
  const engrossa = Number(/^0(?:px)? 0(?:px)? 0(?:px)? (\d+)px /.exec(cartao.sombraMouse)?.[1] ?? 0);
  const antesFeito = comRabicho ? balao(bordaFeita, cartaoFeito, afina ? 1 : cartao.espessura).antes.fundo : sinal.antes?.fundo || 'none';
  const camadaFeita = (c) => (contornoSolto(c) ? 0.6 : (sinal.tintas || []).some((t) => usa(c?.fundo, t)) ? fica : 1);
  const sombraFeita = p.sombra === 'brilho' ? 'none' : p.sombra === 'dura' ? pintarSombra(cartao.sombra, (c) => sobre(comAlfa(c, (ler(c)?.[3] ?? 1) / 2), fc))
    : fica < 1 && cartao.sombra.includes('inset') ? pintarSombra(cartao.sombra, (c) => comAlfa(c, Math.round((ler(c)?.[3] ?? 1) * fica * 100) / 100)) : cartao.sombra;
  // O alerta em negrito, quando a letra dos dados tem esse peso; as outras ficam no mais forte que têm.
  const pesoDoAlerta = letra(dados.fonte)[3].includes(700) ? 700 : 600;
  if (alertaDaLinha.placa === 'transparent') alertaDaLinha.cor = naLista(vermelhoEm, nosDadosDaLinha);
  const dadosDaLinha = naLista((fs) => segundo(sobre(corDados, lista.fundo), linhaTitulo, fs), nosDadosDaLinha);
  const pilula = cab.limite ? sobre(cab.limite, fcab) : cartao.fundo;
  // Os nomes das colunas da Lista em bloco. Perto demais do fundo que a pessoa pôs, ele ganha o mesmo fio do cabeçalho.
  const placa = lista.cabecalho && distancia(lista.cabecalho, area.fundo) > 0.02 ? lista.cabecalho : null;
  const fioDaPlaca = placa && cab.ajustado && contraste(placa, area.fundo) < 3 && !comoDeFabrica(placa, area.fundo, lista.deFabrica) ? `inset 0 0 0 1px ${legivel(placa, [area.fundo], MARCA)}` : null;
  const tracejado = cartao.espessura >= 3 ? 2 : 1; // ao lado do traço grosso, 1 px some
  const bordaDaColuna = sobre(coluna.borda, fc);
  // A faixa escura que some na coluna escura (azul, roxo, rosa) ganha um fio claro embaixo: o do contorno da coluna, se ele se vê.
  const fioDaFaixa = !!faixa && ehEscura(fc) && contraste(faixa, fc) < 3 ? (coluna.espessura && contraste(bordaDaColuna, fc) >= 2.5 ? bordaDaColuna : misturar(fc, '#ffffff', 0.5)) : 'transparent';
  return {
    '--q-texto': corNome, '--q-secundario': corColuna, '--q-fonte': fontCss(titulo.fonte),
    '--q-area': area.fundo, '--q-area-texto': corArea, '--q-area-borda': misturar(area.fundo, p.cru ? cartao.borda : tintaArea, p.cru ? 0.55 : 0.35), '--q-area-mouse': comAlfa(tintaArea, 0.06),
    // Na Lista: a textura fina passa por trás das linhas; malha, pauta e pontos saem de trás delas e voltam aos poucos depois da última.
    '--q-lista-chao': p.granulado ? 'transparent' : area.fundo, '--q-lista-padrao': p.granulado ? 'none' : area.padrao, '--q-lista-tamanho': area.tamanho,
    '--q-coluna': fc, '--q-coluna-padrao': coluna.padrao, '--q-coluna-tamanho': coluna.tamanho, '--q-coluna-borda': `${coluna.espessura}px ${coluna.traco} ${bordaDaColuna}`,
    '--q-fio-da-cor': fioDaFaixa, '--q-coluna-raio': `${coluna.raio ?? limitar(raio + 4, 12, 18)}px`, '--q-coluna-sombra': coluna.sombra,
    '--q-coluna-mouse': p.cru ? 'transparent' : veuDaColuna(mouseDaColuna(corNome)), '--q-coluna-acesa': veuDaColuna(acesa), '--q-mouse-anel': p.cru ? `inset 0 0 0 2px ${corNome}` : 'none',
    '--q-tracejado': `${tracejado}px`, '--q-vazia-borda': `${tracejado}px dashed ${vazia}`,
    '--q-cab': fcab, '--q-cab-tinta': cheio ? fcab : 'transparent', '--q-cab-vao': cheio && !bloco ? '2px' : '0px', '--q-cab-texto': corCab, '--q-cab-secundario': cheio ? noBloco((fs) => segundo(cab.secundario ? sobre(cab.secundario, fcab) : corCab, corCab, fs), fundosDoCab) : corColuna, '--q-cab-mouse': p.cru ? 'transparent' : comAlfa(corCab, 0.1),
    '--q-cab-margem': bloco ? `${cab.margem}px` : '0px', '--q-cab-direita': bloco ? `${cab.margem + folga[0]}px` : '0px', '--q-cab-alto': `${alto}px`, '--q-cab-raio': bloco ? `${cab.raio}px` : '0px', '--q-cab-anel': fioDoBloco,
    '--q-vazia-direita': bloco || !folga[0] ? '0px' : `${-folga[0]}px`, // sem sombra, a caixa vazia vai até onde ela iria; com o bloco em cima, acompanha o bloco
    '--q-mini-cab-corte': bloco ? `inset(2px ${miniLado}px 0 round ${cab.raio ? limitar(cab.raio / 5, 1, 3) : 0}px)` : 'none', '--q-mini-cab-passo': bloco ? `${miniLado}px 1px` : 'none',
    '--q-campo-fundo': campoDoBloco || cartao.fundo, '--q-campo-texto': campoTexto, '--q-cab-antes-renomear': aoRenomear(cab.sinal.antes), '--q-cab-depois-renomear': aoRenomear(cab.sinal.depois),
    '--q-cab-linha': bloco ? 'none' : linha, '--q-cab-linha-altura': `${e}px`, '--q-campo-folga': !bloco && e > 2 ? `${2 + 2 * e}px` : '0px', '--q-cab-linha-margem': cheio ? '0px' : 'var(--q-margem)', '--q-cab-imagem': cab.sinal.imagem || 'none', '--q-cab-imagem-renomear': fiosAltos ? 'none' : cab.sinal.imagem || 'none',
    '--q-ponta': ponta, '--q-ponta-lado': `${lado}px`, '--q-ponta-margem': cheio ? '1px' : 'var(--q-margem)', '--q-ponta-baixo': `${e / 2 - lado / 2}px`, '--q-ponta-resto': `${-(e / 2 + lado / 2)}px`,
    // passou do limite: no cabeçalho cheio, uma pílula com o fundo do cartão; no outro, a cor de atraso basta
    '--q-limite': vermelhoEm([cheio ? pilula : fcab]), '--q-limite-fundo': cheio ? pilula : 'transparent', '--q-limite-recuo': cheio ? '6px' : '0px', '--q-limite-lugar': cheio ? 'center' : 'baseline',
    '--q-nome-fonte': fontCss(nome.fonte), '--q-nome-tamanho': `${meio(nome.tamanho)}px`, '--q-nome-peso': nome.peso, '--q-nome-caixa': nome.caixa, '--q-nome-espaco': nome.espaco,
    '--q-cartao': cartao.fundo, '--q-cartao-imagem': sinal.imagem || 'none', '--q-campo-imagem': semPe(sinal.imagem), '--q-cartao-imagem-origem': aPartirDaOrigem(sinal.imagem), '--q-cartao-mouse': fundoMouse, '--q-cartao-feito': cartaoFeito, '--q-cartao-veu': !sinal.imagem ? 'none' : `linear-gradient(${fica < 1 && daMancha.length ? comAlfa(fc, Math.round((1 - fica) * 100) / 100) : comAlfa(cartaoFeito, 0.45)} 0 0)`,
    '--q-raio': `${raio}px`, '--q-contorno': contornos[0], '--q-contorno-2': contornos[1] || contornos[0], '--q-contorno-3': contornos[2] || contornos[0],
    '--q-espessura': `${cartao.espessura}px`, '--q-espessura-inteira': `${cartao.espessura ? Math.max(1, Math.floor(cartao.espessura)) : 0}px`, '--q-teto-feito': afina ? '1px' : '99px',
    '--q-traco': traco, '--q-traco-mouse': cartao.tracoMouse || traco, '--q-borda': cartao.espessura ? cartao.borda : 'transparent', '--q-borda-mouse': cartao.espessura ? bordaMouse : 'transparent', '--q-borda-feito': cartao.espessura ? bordaFeita : 'transparent', '--q-borda-feito-mouse': cartao.espessura ? misturar(bordaFeita, bordaMouse, 0.5) : 'transparent',
    '--q-sombra': cartao.sombra, '--q-sombra-mouse': cartao.sombraMouse, '--q-sombra-foco': `0 0 0 2px ${fc}${cartao.sombra === 'none' ? '' : `,${cartao.sombra}`}`, '--q-sombra-feito': sombraFeita, '--q-folga-direita': `${folga[0]}px`, '--q-folga-baixo': `${folga[1]}px`,
    '--q-arquivado': legivel(misturar(cartaoFeito, corTitulo, 0.45), [cartaoFeito], 2), '--q-linha-arquivado': legivel(misturar(lista.fundo, linhaTitulo, 0.45), [lista.fundo], 2),
    '--q-arquivado-traco': traco === 'dashed' ? 'dotted' : 'dashed', '--q-arquivado-px': traco === 'dashed' ? '2px' : '1px', // onde todo cartão é tracejado, o arquivado é pontilhado
    '--q-titulo': corTitulo, '--q-titulo-tamanho': `${meio(titulo.tamanho)}px`, '--q-titulo-altura': titulo.altura, '--q-titulo-peso': titulo.peso, '--q-titulo-espaco': titulo.espaco, '--q-titulo-caixa': titulo.caixa, '--q-titulo-lado': titulo.lado,
    '--q-titulo-linha': sinal.linha || '0', '--q-titulo-sobra': sinal.linha ? '0px' : '3px', '--q-titulo-respiro': sinal.linha ? '2px' : '0px', '--q-titulo-fim': sinal.linha ? '4px' : '0px', '--q-titulo-corte': sinal.linha ? 'content-box' : 'padding-box', '--q-titulo-marca': sinal.marca || 'none', '--q-titulo-marca-feito': marcaFeita(sinal.marca, cartao.fundo), '--q-titulo-feito': tituloFeito,
    '--q-dados': corDados, '--q-dados-fonte': fontCss(dados.fonte), '--q-dados-tamanho': `${dados.tamanho}px`, '--q-risco': comAlfa(misturar(corDados, cartao.fundo, 0.4), 0.55),
    '--q-etiqueta': etiqueta, '--q-etiqueta-texto': etiquetaTexto, '--q-etiqueta-feito': etiquetaFeita, '--q-etiqueta-texto-feito': letraFeita, '--q-etiqueta-anel': p.cru && (!dados.etiqueta || contraste(sobEtiqueta[0], cartao.fundo) < 3) ? `inset 0 0 0 1px ${corDados}` : 'none',
    '--q-circulo': circulo, '--q-circulo-texto': circuloTexto, '--q-circulo-feito': circuloFeito,
    '--q-botao': botao, '--q-botao-mouse': botaoMouse, '--q-botao-texto': botaoTexto,
    '--q-foco': foco(cartao.fundo), '--q-coluna-foco': foco(fc), '--q-cab-foco': foco(fcab), '--q-area-foco': foco(area.fundo), '--q-atraso': alertaDoCartao.cor, '--q-atraso-placa': alertaDoCartao.placa, '--q-atraso-recuo': alertaDoCartao.placa === 'transparent' ? '0px' : '6px', '--q-alerta-peso': pesoDoAlerta,
    '--q-aberto': legivel(corDados, fundosDosDados, MARCA), '--q-andamento': sinalDe('#2f6fdb'), '--q-feito': sinalDe('#2f9e44'),
    '--q-pri-1': prioridade('#c62828'), '--q-pri-2': prioridade('#d9730d'), '--q-pri-3': prioridade('#2f6fdb'), '--q-pri-miolo': colorido ? '#ffffff' : 'transparent', '--q-pri-anel': colorido ? '0 0 0 1.5px #ffffff' : 'none',
    '--q-linha': lista.fundo, '--q-linha-imagem': lista.imagem, '--q-linha-feita': linhaFeitaFundo, '--q-linha-feita-mouse': linhaFeitaMouse, '--q-linha-imagem-feito': marcaFeita(lista.imagem, linhaFeitaFundo, 0.5), '--q-linha-marca': lista.marca, '--q-linha-marca-feito': marcaFeita(lista.marca, linhaFeitaFundo), '--q-linha-mouse': linhaMouse,
    '--q-linha-imagem-feito-mouse': marcaFeita(lista.imagem, linhaFeitaMouse, 0.5), '--q-linha-imagem-arquivado': marcaFeita(naArquivada(lista.imagem), linhaFeitaFundo, 0.5), '--q-linha-imagem-arquivado-mouse': marcaFeita(naArquivada(lista.imagem), linhaFeitaMouse, 0.5), '--q-linha-marca-feito-mouse': marcaFeita(lista.marca, linhaFeitaMouse), '--q-linha-borda-feito-mouse': semContorno ? 'transparent' : contornoFeitoMouse,
    '--q-linha-borda': semContorno ? '1px solid transparent' : `1px ${traco === 'double' ? 'solid' : traco} ${linhaBorda}`, '--q-linha-borda-feito': semContorno ? 'transparent' : linhaFeita, '--q-linha-borda-mouse': linhaBordaMouse,
    '--q-linha-titulo': linhaTitulo, '--q-linha-dados': dadosDaLinha, '--q-linha-titulo-feito': legivel(dadosDaLinha, [lista.fundo, ...(lista.marca !== 'none' ? marcasFeitas(lista.fundo) : [])], 4.5), '--q-linha-atraso': alertaDaLinha.cor, '--q-linha-atraso-placa': alertaDaLinha.placa, '--q-linha-atraso-recuo': alertaDaLinha.placa === 'transparent' ? '0px' : '6px',
    '--q-bolinha': anel ? `${some ? 'inset 0 0 0 4px' : '0 0 0 1px'} ${anel}` : 'none', '--q-bolinha-margem': anel && !some ? '1px' : '0px',
    '--q-lista-regua': placa ? [...camadasDe(lista.cabecalhoImagem).filter((c) => c !== 'none').map((c) => (/^[\w-]+\([^/]*\)$/.test(c) ? `${c} border-box` : c)), `linear-gradient(${placa} 0 0)`].join() : lista.regua || 'none', '--q-lista-regua-vao': !placa && lista.regua && lista.regua !== 'none' ? '6px' : '0px',
    '--q-lista-cab-altura': placa ? '32px' : 'calc(24px + var(--q-lista-regua-vao))', '--q-lista-cab-raio': placa ? `${Math.min(16, lista.cabecalhoRaio ?? cab.raio)}px` : lista.cabecalhoRaio !== null ? `${lista.cabecalhoRaio}px` : 'min(12px,var(--q-raio))',
    '--q-lista-cab-texto': placa ? noBloco((fs) => legivelEm(lista.cabecalhoTexto || corArea, fs), [placa, ...coresDoDegrade(lista.cabecalhoImagem, placa)]) : corArea, '--q-lista-cab-sombra': [placa && lista.cabecalhoSombra !== 'none' && lista.cabecalhoSombra, fioDaPlaca].filter(Boolean).join() || 'none',
    '--q-mini-coluna': [coluna.espessura ? `0 0 0 ${Math.min(1, coluna.espessura)}px ${bordaDaColuna}` : '', coluna.sombra === 'none' ? '' : emMiniatura(coluna.sombra)].filter(Boolean).join() || 'none',
    '--q-mini-borda': mini ? `${mini}px ${traco === 'double' ? 'solid' : traco} ${cartao.borda}` : '0 solid transparent',
    '--q-mini-sombra': sinal.previa?.sombra || (folga[0] && cartao.sombra !== 'none' ? `1px 1px 0 ${p.sombra === 'dura' ? cartao.borda : 'rgba(60,40,20,.28)'}` : p.sombra === 'brilho' ? `0 0 4px ${comAlfa(p.brilhoCor, 0.6)}` : 'none'),
    '--q-mini-imagem': sinal.previa?.imagem || [sinal.imagem, miniLinha].filter(Boolean).join() || 'none', '--q-mini-marca': sinal.previa?.marca || (sinal.marca && tintas[0]) || 'transparent',
    ...camada('antes', sinal.antes), ...camada('depois', sinal.depois), '--q-antes-feito': camadaFeita(sinal.antes), '--q-antes-fundo-feito': antesFeito, '--q-antes-fundo-mouse': comRabicho ? balao(bordaMouse, fundoMouse, cartao.espessura + engrossa).antes.fundo : sinal.antes?.fundo || 'none', ...vira('antes', sinal.antes, contornoSolto(sinal.antes) || comRabicho), '--q-cai-passo': comRabicho ? '2px' : '0px', '--q-rabicho-folga': comRabicho ? '6px' : '0px', ...vira('depois', sinal.depois), ...camada('cab-antes', cab.sinal.antes), ...camada('cab-depois', cab.sinal.depois), ...estreita('cab-antes', cab.sinal.antes), ...estreita('cab-depois', cab.sinal.depois),
  };
}

const guardados = new Map();
function resolver(visual, n, cores) {
  const limpo = visualGuardado(visual) || 'grafite';
  const faixas = Array.isArray(cores) && cores.length ? Object.freeze(cores.map((c) => sobre(corDaColuna(c), '#ffffff'))) : null;
  const chave = `${n}|${faixas ? faixas.join() : ''}|${assinaturaVisual(limpo)}`;
  if (!guardados.has(chave)) {
    if (guardados.size > 600) guardados.clear();
    const { id, referencia } = arquivoDoEstilo(limpo);
    const S = resolveStyle({ visual: limpo }); const ref = resolveStyle({ visual: referencia });
    const onde = { n, faixa: faixas?.[n] ?? null, faixas, galho: galhoDaColuna(S, n, faixas), galhoDeRef: galhoDaColuna(ref, n, faixas) };
    const feita = formula(S, ref, onde.galho);
    const r = aplicarArquivo(id, S, ref, onde, feita);
    guardados.set(chave, { area: { backgroundColor: r.area.fundo, backgroundImage: r.area.padrao, backgroundSize: r.area.tamanho }, vars: variaveis(r, S, feita.p, onde.faixa) });
  }
  return guardados.get(chave);
}

/** O visual da área do quadro: o fundo e as variáveis que o quadro.css lê. As cores por galho saem na da primeira coluna. */
export function estiloDoQuadro(visual) {
  const { area, vars } = resolver(visual, 0);
  return { ...area, ...vars };
}

/**
 * O que muda na coluna de número `n` (a partir de 0). Vai no `style` da coluna e da linha da Lista. `cores` são as cores das faixas,
 * de todas as colunas em ordem: o cartão usa a cor da paleta mais próxima da faixa. Sem elas, vale o galho n.
 */
export function estiloDaColuna(visual, n, cores) {
  const primeira = resolver(visual, 0).vars;
  return Object.fromEntries(Object.entries(resolver(visual, n, cores).vars).filter(([k, v]) => primeira[k] !== v));
}
