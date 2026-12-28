// A janela original recebe uma cópia só para leitura. O texto vem do mesmo cartão que a pessoa abriu.
window.janelaDoRamifica = (() => {
  'use strict';
  const raiz = document.getElementById('raiz-do-ramifica');
  const arvore = ReactDOM.createRoot(raiz);
  const Q = window.RamificaQuadro;
  let gravacoes = 0, quadro, cartoes, aberto, acionador, janela;
  const guarda = {
    entrar: async () => ({ok: true, valor: {mapas: [quadro]}}),
    mudou: () => { gravacoes++; throw new Error('O quadro é somente para leitura.'); }
  };
  const apoio = {
    ramifica: {guarda: () => guarda, entrada: {sessaoAtual: async () => null}},
    podeMudarNaConta: () => false,
    ir() {}, aviso() {}
  };
  const Tela = Q.criar(React, apoio);

  function parte(tipo, classe, texto) {
    const el = document.createElement(tipo);
    el.className = classe;
    if (texto != null) el.textContent = texto;
    return el;
  }

  function avatar(nome) {
    const el = parte('span', 'd11-avatar', nome.slice(0, 2));
    el.title = nome;
    el.setAttribute('aria-hidden','true');
    return el;
  }

  function par(rotulo, valor) {
    const el = parte('div','d11-par');
    el.append(parte('span','d11-legenda',rotulo), parte('strong','',valor));
    return el;
  }

  function data(at) {
    return new Intl.DateTimeFormat('pt-BR', {day:'2-digit', month:'short', hour:'2-digit', minute:'2-digit'}).format(at);
  }

  function cabecalho(jc, c) {
    const agente = c.own.owner || 'Sem agente';
    const topo = parte('div','d11-quem');
    topo.append(avatar(agente), par('Responsável', agente));
    if (c.equipe) topo.append(par('Equipe', c.equipe));
    topo.append(parte('span','d11-estado',c.estado));
    jc.querySelector('.d11-quem')?.remove();
    jc.querySelector('.jc-topo').prepend(topo);
    jc.dataset.situacao = c.estado;
    jc.style.setProperty('--percentual', c.own.progress + '%');
    jc.querySelector('.d11-fecho')?.remove();
    if (c.section !== 'concluido') return;
    const faixa = parte('div','d11-fecho');
    const aprovacao = c.activity.find(a => a.text === 'aprovou');
    if (aprovacao) faixa.append(par('Aprovada por ' + aprovacao.by, data(aprovacao.at)));
    else if (c.activity.length) faixa.append(par('Concluída em', data(c.activity[0].at)));
    const tempo = jc.querySelector('.jc-dir .campo-d:nth-child(7) .valor');
    if (tempo && c.own.time) faixa.append(par('Tempo de trabalho', tempo.textContent));
    const pessoas = new Set([c.own.owner, ...c.activity.map(a => a.by), ...c.own.comments.map(a => a.by)].filter(Boolean));
    if (pessoas.size) {
      const time = parte('div','d11-participantes');
      time.append(parte('span','d11-legenda','Participaram'));
      const lista = parte('div','d11-lista');
      for (const nome of pessoas) {
        const p = parte('span','d11-pessoa');
        p.append(avatar(nome),document.createTextNode(nome));
        lista.append(p);
      }
      time.append(lista);
      faixa.append(time);
    }
    jc.querySelector('.jc-topo').after(faixa);
  }

  function anexos(nota, texto) {
    nota.parentElement.querySelector('.d11-referencias')?.remove();
    const nomes = texto.split('\nANEXOS\n')[1]?.match(/\.delta-11\/[^\s]+?\.(?:png|jpe?g|md|pdf)\b/gi);
    if (!nomes?.length) return;
    const grupo = parte('section','d11-referencias');
    grupo.append(parte('h3','','Anexos citados'));
    const lista = parte('div','d11-lista');
    for (const nome of new Set(nomes)) {
      const item = parte('span','d11-arquivo');
      item.title = nome;
      const imagem = /\.(png|jpe?g)$/i.test(nome);
      item.append(parte('span', imagem ? 'icone imagem' : 'icone arquivo'),document.createTextNode(nome.split('/').pop()));
      lista.append(item);
    }
    grupo.append(lista);
    nota.after(grupo);
  }

  function pedido(jc, c) {
    const nota = jc.querySelector('.jc-titulo + div[style*="pre-wrap"]');
    if (!nota) return;
    const texto = c.own.note || '';
    const tipo = c.registro ? 'registro' : 'brief';
    nota.dataset.rotulo = c.registro ? 'Registro' : 'Brief';
    let alternar = nota.querySelector('.d11-brief');
    if (!alternar) {
      const resumo = parte('div', 'd11-resumo');
      const resto = parte('div', 'd11-continuacao');
      resto.id = 'd11-brief-completo';
      resto.append(parte('div', ''));
      resto.inert = true;
      alternar = parte('button', 'd11-brief');
      alternar.type = 'button';
      alternar.setAttribute('aria-controls', resto.id);
      alternar.setAttribute('aria-expanded', 'false');
      alternar.addEventListener('click', () => {
        const abrir = resto.inert;
        resto.inert = !abrir;
        alternar.setAttribute('aria-expanded', String(abrir));
        alternar.textContent = (abrir ? 'Recolher ' : 'Ver ') + nota.dataset.rotulo.toLowerCase() + (abrir ? '' : ' completo');
        if (!abrir) jc.querySelector('.jc-titulo').scrollIntoView({block: 'nearest'});
      });
      nota.replaceChildren(resumo, resto, alternar);
    }
    // Mantém o mesmo botão, a continuação aberta e a posição da leitura na atualização.
    const resto = nota.querySelector('.d11-continuacao');
    const primeiro = texto.match(/^POR QUE FAZER\s*\n(.+)/m)?.[1] || texto.split('\n', 1)[0];
    const resumo = primeiro.length > 220 ? primeiro.slice(0, 219) + '…' : primeiro;
    nota.querySelector('.d11-resumo').textContent = resumo || 'Texto indisponível';
    if (resto.firstChild.textContent !== texto) resto.firstChild.textContent = texto;
    alternar.hidden = !texto;
    alternar.textContent = resto.inert ? 'Ver ' + tipo + ' completo' : 'Recolher ' + tipo;
    anexos(nota, texto);
  }

  function preencher(jc) {
    const c = cartoes.get(aberto);
    if (!c) return;
    cabecalho(jc, c);
    pedido(jc, c);
    jc.querySelector('.d11-registro')?.remove();
    const ficha = parte('div','d11-registro');
    if (c.createdAt) ficha.append(par('Criada em', data(c.createdAt)));
    ficha.append(par('ID da tarefa', c.codigo));
    jc.querySelector('.jc-dir').append(ficha);
  }

  function fundoInerte(inativo) {
    for (const seletor of ['#barra', '.filtros-do-quadro', '#area']) {
      document.querySelector(seletor).inert = inativo;
    }
  }

  function fechar() {
    const id = acionador;
    janela = aberto = acionador = null;
    arvore.render(null);
    fundoInerte(false);
    const volta = document.querySelector('#conteudo [data-cartao="' + CSS.escape(id) + '"]');
    (volta || document.getElementById('voltar-ao-painel')).focus({preventScroll:true});
  }

  // As relações também abrem cartões pelo código. Tarefas com título igual continuam distintas.
  document.addEventListener('quadro-abrir-cartao', e => { aberto = e.detail; });
  new MutationObserver(() => {
    const jc = raiz.querySelector('.jc');
    if (jc === janela) return;
    if (!jc) {
      if (janela) fechar();
      return;
    }
    janela = jc;
    fundoInerte(true);
    preencher(jc);
    jc.querySelector('button[aria-label="Fechar"]')?.focus({preventScroll:true});
  }).observe(raiz, {childList:true, subtree:true});

  function abrir(id) {
    aberto = acionador = id;
    Q.pedirAbertura(quadro.id, id);
    arvore.render(React.createElement(Tela, {acesso:false, semAcesso:null}));
  }

  function atualizar(secoes, novos) {
    cartoes = novos;
    // A janela admite texto simples. Reserva o campo e deixa a continuação a cargo desta página.
    const cards = Array.from(cartoes.values(), c => ({...c, own:{...c.own, note:' ', checklist:[]}}));
    quadro = {id:'leitura', titulo:'Quadro', mapa:{kind:'board', sections:secoes, cards, tags:[]}};
    if (!aberto) return;
    if (!cartoes.has(aberto)) return fechar();
    Q.carregar(apoio, true).then(() => {
      if (janela) preencher(janela);
    });
  }

  return {abrir, atualizar, gravacoes: () => gravacoes};
})();
