// O mapa no celular (E3): o cálculo do enquadrar e os gestos. Puro, sem React; o index.html importa como os outros de lib/.
// Celular é a janela com 900 px ou menos de largura (sistema.md, "Larguras"), com toque ou com mouse.

export const CONSULTA = '(max-width: 900px)';
export const LETRA_MINIMA = 12; // px na tela, a menor letra das ideias ao abrir
export const ZOOM_MAXIMO = 2.5;
export const ZOOM_MINIMO = 0.2; // com o mapa maior que isto, o enquadrar pode ir abaixo (ver limiteMinimo)
const MARGEM = 16;
const TOPO = 24;

export function eCelular() {
  return typeof matchMedia === 'function' && matchMedia(CONSULTA).matches;
}

// Chama `aoMudar(ehCelular)` quando a janela cruza os 900 px. Devolve quem desliga.
export function vigiarCelular(aoMudar) {
  if (typeof matchMedia !== 'function') return () => {};
  const mq = matchMedia(CONSULTA);
  const f = () => aoMudar(mq.matches);
  mq.addEventListener ? mq.addEventListener('change', f) : mq.addListener(f);
  return () => (mq.removeEventListener ? mq.removeEventListener('change', f) : mq.removeListener(f));
}

// A menor letra de ideia, em px do mapa (sem zoom), lida das ideias que estão na tela. 14 se não achar nenhuma.
export function menorLetra(raiz) {
  let menor = Infinity;
  if (raiz && raiz.querySelectorAll) {
    raiz.querySelectorAll('[data-measure]').forEach((el) => {
      const px = parseFloat(getComputedStyle(el).fontSize);
      if (px > 0 && px < menor) menor = px;
    });
  }
  return Number.isFinite(menor) ? menor : 14;
}

// O zoom que mostra o mapa inteiro na tela W x H, de qualquer tamanho (sem piso: um mapa enorme vai abaixo de 20%).
export function zoomDeEnquadrar(b, W, H) {
  const k = Math.min((W - 2 * MARGEM) / Math.max(b.w, 1), (H - 2 * MARGEM) / Math.max(b.h, 1));
  return Math.max(0.01, Math.min(1, k));
}

// O menor zoom que a pinça e o "Reduzir" aceitam: o de sempre, ou o do mapa inteiro se ele for ainda menor.
export function limiteMinimo(b, W, H) {
  return Math.min(ZOOM_MINIMO, zoomDeEnquadrar(b, W, H));
}

// "Enquadrar o mapa": mostra o mapa inteiro, centrado. Devolve a vista { k, x, y }.
export function enquadrar({ bounds: b, W, H }) {
  const k = zoomDeEnquadrar(b, W, H);
  return { k, x: W / 2 - (b.x + b.w / 2) * k, y: H / 2 - (b.y + b.h / 2) * k };
}

// A vista ao abrir: a maior aproximação que mostra o mapa inteiro, nunca com a letra abaixo de 12 px na tela.
// Se não couber assim, fica nesse limite, com a ideia central no alto e no meio.
// `raiz` é a caixa da ideia central ({ x, y, w, h } do layout); `fonte`, a menor letra em px do mapa (menorLetra).
export function abrir({ bounds: b, raiz, W, H, fonte }) {
  const kLetra = LETRA_MINIMA / Math.max(fonte || 14, 1);
  const kInteiro = zoomDeEnquadrar(b, W, H);
  if (kInteiro >= kLetra) {
    const k = Math.min(kInteiro, ZOOM_MAXIMO);
    return { k, x: W / 2 - (b.x + b.w / 2) * k, y: Math.max(H / 2 - (b.y + b.h / 2) * k, TOPO - b.y * k) };
  }
  const r = raiz || { x: b.x + b.w / 2, y: b.y, w: 0, h: 0 };
  return { k: kLetra, x: W / 2 - (r.x + r.w / 2) * kLetra, y: TOPO - r.y * kLetra };
}

// O zoom em torno de um ponto (cx, cy) da tela, com os limites do mapa. Devolve a vista nova.
export function zoomEm(v, fator, cx, cy, minimo = ZOOM_MINIMO) {
  const k = Math.max(minimo, Math.min(ZOOM_MAXIMO, v.k * fator));
  return { k, x: cx - (cx - v.x) * (k / v.k), y: cy - (cy - v.y) * (k / v.k) };
}

// Os gestos: um dedo arrasta; dois dedos aproximam e afastam (e arrastam junto). Nada aqui muda o mapa.
// `vista()` devolve { k, x, y }; `mudar(v)` a aplica; `minimo()` é o menor zoom. Devolve quem desliga.
export function ligarGestos(el, { vista, mudar, minimo = () => ZOOM_MINIMO, ativo = () => true, tocar = (alvo) => { if (alvo.dataset.abrirGalhoCelular) alvo.click(); } }) {
  const dedos = new Map();
  let base = null; // o estado no começo do gesto atual
  let toque = null;
  const capturar = (alvo, id) => {
    try { alvo.setPointerCapture(id); } catch (_) { /* sem captura: segue sem */ }
  };
  const cancelarToque = () => { toque = null; };
  // Um toque aciona uma coisa só: o que ele abre pode pôr outro botão debaixo do dedo antes do clique que o navegador gera em seguida.
  let soltarClique = () => {};
  const engolirClique = () => {
    soltarClique();
    const parar = (e) => {
      if (e.detail === 0) return; // teclado e click() do código
      e.preventDefault(); e.stopPropagation(); soltarClique();
    };
    const soltar = () => {
      clearTimeout(prazo);
      window.removeEventListener('click', parar, true);
      window.removeEventListener('pointerdown', soltar, true);
    };
    const prazo = setTimeout(soltar, 500);
    window.addEventListener('click', parar, true);
    window.addEventListener('pointerdown', soltar, true);
    soltarClique = soltar;
  };

  const ponto = (e) => {
    const r = el.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };
  const recomecar = () => {
    const ps = [...dedos.values()];
    if (ps.length === 1) base = { v: vista(), p: ps[0] };
    else if (ps.length >= 2) {
      const [a, b] = ps;
      base = { v: vista(), c: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }, d: Math.max(Math.hypot(a.x - b.x, a.y - b.y), 1) };
    } else base = null;
  };

  const baixo = (e) => {
    if (!ativo()) return;
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    const p = ponto(e);
    const alvo = e.target.closest?.('[data-abrir-galho-celular], [data-ideia-toque]');
    if (!dedos.size && alvo) toque = { id: e.pointerId, origem: p, alvo, inicio: e.timeStamp };
    else cancelarToque();
    dedos.set(e.pointerId, p);
    capturar(el, e.pointerId);
    recomecar();
  };
  const mexe = (e) => {
    if (!dedos.has(e.pointerId) || !base) return;
    const p = ponto(e);
    if (toque?.id === e.pointerId) {
      if (Math.hypot(p.x - toque.origem.x, p.y - toque.origem.y) < 6) return;
      cancelarToque();
    }
    dedos.set(e.pointerId, p);
    const ps = [...dedos.values()];
    if (ps.length === 1 && base.p) {
      mudar({ ...base.v, x: base.v.x + ps[0].x - base.p.x, y: base.v.y + ps[0].y - base.p.y });
    } else if (ps.length >= 2 && base.d) {
      const [a, b] = ps;
      const c = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
      const k = Math.max(minimo(), Math.min(ZOOM_MAXIMO, base.v.k * (Math.hypot(a.x - b.x, a.y - b.y) / base.d)));
      const f = k / base.v.k;
      mudar({ k, x: c.x - (base.c.x - base.v.x) * f, y: c.y - (base.c.y - base.v.y) * f });
    }
  };
  const cima = (e) => {
    if (!dedos.delete(e.pointerId)) return;
    const candidato = toque?.id === e.pointerId ? toque : null;
    cancelarToque();
    recomecar();
    if (!candidato || e.type !== 'pointerup' || !ativo() || !candidato.alvo.isConnected) return;
    const p = ponto(e);
    if (e.timeStamp - candidato.inicio > 400 || Math.hypot(p.x - candidato.origem.x, p.y - candidato.origem.y) >= 6) return;
    engolirClique();
    tocar(candidato.alvo);
  };
  const resetar = () => { dedos.clear(); cancelarToque(); recomecar(); };

  el.addEventListener('pointerdown', baixo);
  el.addEventListener('pointermove', mexe);
  el.addEventListener('pointerup', cima);
  el.addEventListener('pointercancel', cima);
  el.addEventListener('lostpointercapture', cima);
  window.addEventListener('blur', resetar);
  return () => {
    soltarClique();
    el.removeEventListener('pointerdown', baixo);
    el.removeEventListener('pointermove', mexe);
    el.removeEventListener('pointerup', cima);
    el.removeEventListener('pointercancel', cima);
    el.removeEventListener('lostpointercapture', cima);
    window.removeEventListener('blur', resetar);
  };
}

// Os rótulos (computador e celular): cada campo com o rótulo ligado, e cada botão só de ícone com o nome da dica.
// Roda sobre o que já está na página e de novo a cada mudança dela. Devolve quem desliga.
let contador = 0;
export function rotular(raiz) {
  raiz.querySelectorAll('label:not([for])').forEach((label) => {
    if (label.querySelector('input, select, textarea')) return;
    let alvo = label.nextElementSibling;
    while (alvo && !/^(INPUT|SELECT|TEXTAREA)$/.test(alvo.tagName)) alvo = alvo.querySelector ? alvo.querySelector('input, select, textarea') || alvo.nextElementSibling : null;
    if (!alvo) alvo = label.parentElement && label.parentElement.parentElement && label.parentElement.parentElement.querySelector('input, select, textarea');
    if (!alvo || alvo.type === 'hidden') return;
    if (!alvo.id) alvo.id = 'rf-campo-' + ++contador;
    label.setAttribute('for', alvo.id);
  });
  raiz.querySelectorAll('input:not([type="hidden"]):not([aria-label]), select:not([aria-label]), textarea:not([aria-label])').forEach((campo) => {
    if (campo.labels && campo.labels.length) return;
    const nome = campo.getAttribute('placeholder') || campo.getAttribute('data-tip') || campo.getAttribute('name');
    if (nome) campo.setAttribute('aria-label', nome);
  });
  raiz.querySelectorAll('button:not([aria-label]), [role="button"]:not([aria-label])').forEach((botao) => {
    if (botao.textContent.trim()) return;
    const nome = botao.getAttribute('data-tip') || botao.getAttribute('title');
    if (nome) botao.setAttribute('aria-label', nome);
  });
}

// O que só vale no celular, posto na página (a marca `data-acao-principal` só existe onde a tela a usa):
// - lista: o primeiro cartão (cada cartão vira botão pela tecla Tab); sem cartões, "Sair";
// - mapa: "Enquadrar o mapa" da barra.
// - mapa, no computador: "Estilo do mapa", o botão escuro da barra.
// No computador, essas marcas saem, para a ação principal ser a do computador.
export function marcarPrincipal(raiz) {
  const cel = eCelular();
  const poe = (el, sim) => (sim ? el.setAttribute('data-acao-principal', '') : el.removeAttribute('data-acao-principal'));
  const cartoes = [...raiz.querySelectorAll('[data-cartao]')].filter((c) => c.closest('[data-tela]')?.getAttribute('data-tela') === 'lista');
  cartoes.forEach((c, i) => {
    c.setAttribute('role', 'button'); c.setAttribute('tabindex', '0');
    const titulo = c.querySelector('[data-titulo]');
    if (titulo) c.setAttribute('aria-label', titulo.textContent.trim());
    poe(c, cel && i === 0);
  });
  raiz.querySelectorAll('[data-sair]').forEach((el) => poe(el, cel && cartoes.length === 0));
  raiz.querySelectorAll('[data-novo-mapa]').forEach((el) => poe(el, !cel));
  raiz.querySelectorAll('[data-enquadrar]').forEach((el) => poe(el, cel));
  raiz.querySelectorAll('[data-estilo]').forEach((el) => poe(el, !cel));
}

// Liga na página: os rótulos, as marcas do celular e Enter/Espaço no cartão. Devolve quem desliga.
export function ligarPagina(raiz = document.body) {
  let espera = 0;
  const rodar = () => { espera = 0; rotular(raiz); marcarPrincipal(raiz); };
  const obs = new MutationObserver(() => { if (!espera) espera = requestAnimationFrame(rodar); });
  obs.observe(raiz, { childList: true, subtree: true });
  const aoTeclar = (e) => {
    const c = e.target && e.target.closest && e.target.closest('[data-cartao]');
    if (c && e.target === c && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); c.click(); }
  };
  raiz.addEventListener('keydown', aoTeclar);
  const solta = vigiarCelular(rodar);
  rodar();
  return () => { obs.disconnect(); if (espera) cancelAnimationFrame(espera); raiz.removeEventListener('keydown', aoTeclar); solta(); };
}
