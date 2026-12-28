// A página acompanha a camada aberta. A única seleção é a equipe que a pessoa quer ver.
(() => {
  'use strict';
  const h = React.createElement;
  const janela = window.janelaDoRamifica;
  const conteudo = document.getElementById('conteudo');
  const abas = document.getElementById('abas');
  const filtros = document.querySelector('.filtros-do-quadro');
  const botaoTema = document.getElementById('botao-tema');
  const voltar = document.getElementById('voltar-ao-painel');
  const situacao = document.getElementById('situacao');
  const quadro = ReactDOM.createRoot(conteudo);
  const barra = ReactDOM.createRoot(abas);
  const colunas = [
    {id:'a_fazer', name:'A fazer', color:'#a1a1aa'},
    {id:'fazendo', name:'Fazendo', color:'#2f6fdb'},
    {id:'bloqueado', name:'Esperando o dono', color:'#d9a300'},
    {id:'revisao', name:'Conferindo', color:'#7c3aed'},
    {id:'concluido', name:'Concluídas', color:'#2f9e44'}
  ];

  function icone(tamanho, ...formas) {
    return h('svg', {width:tamanho, height:tamanho, viewBox:'0 0 24 24', fill:'none',
      stroke:'currentColor', strokeWidth:2, strokeLinecap:'round', strokeLinejoin:'round',
      'aria-hidden':true}, ...formas);
  }
  const risco = d => h('path', {d});
  const circulo = h('circle', {cx:12, cy:12, r:9});
  const sinais = {
    a_fazer: icone(17, h('circle', {cx:12, cy:12, r:9, strokeDasharray:'3 3.3', strokeWidth:1.7})),
    fazendo: icone(17, circulo, h('path', {d:'M12 6a6 6 0 0 1 0 12Z', stroke:'none', fill:'currentColor'})),
    bloqueado: icone(18, risco('M7 11V6a1.5 1.5 0 0 1 3 0v4-6a1.5 1.5 0 0 1 3 0v6-5a1.5 1.5 0 0 1 3 0v6-3a1.5 1.5 0 0 1 3 0v6a7.5 7.5 0 0 1-13 5L2.5 14a1.7 1.7 0 0 1 2.5-2l2 2Z')),
    revisao: icone(18, risco('M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7S2 12 2 12Z'), h('circle', {cx:12, cy:12, r:3})),
    concluido: icone(17, circulo, risco('m8 12 3 3 5-6')),
    pergunta: icone(14, risco('M20 15a3 3 0 0 1-3 3H9l-5 3V7a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3Z'), risco('M8 9h8m-8 4h5')),
    agente: icone(12, risco('M12 8V4H8'), h('rect', {x:4,y:8,width:16,height:12,rx:2}), risco('M2 14h2m16 0h2M15 13v2M9 13v2')),
    calendario: icone(14, h('rect', {x:3,y:5,width:18,height:16,rx:3}), risco('M7 3v4m10-4v4M3 10h18')),
    relogio: icone(12, circulo, risco('M12 7v5l3 2')),
    pausa: icone(13, risco('M8 5v14m8-14v14')),
    cadeado: icone(12, h('rect', {x:5,y:11,width:14,height:10,rx:2}), risco('M8 11V7a4 4 0 0 1 8 0v4'))
  };

  let equipe = '', equipes = [], mapas = [], cartoes = new Map();
  let ultimaLeitura = '', hoje = '';
  function lerDados(dados) {
    const camada = dados.camada_atual;
    const abertos = dados.mapas.filter(m => !m.naLixeira);
    const deEquipe = m => m.id.startsWith('funcionalidade-');
    const atual = abertos.find(m => m.id === 'camada-' + camada) || abertos.find(m => !deEquipe(m));
    const times = camada === 5 ? abertos.filter(deEquipe) : [];
    const todos = atual ? [atual, ...times] : times;
    const tarefas = new Map();
    for (const m of todos) {
      // O código de uma tarefa só é único no seu mapa, inclusive nas relações.
      const chave = id => JSON.stringify([m.id, id]);
      for (const c of m.mapa.cards) {
        if (c.archived) continue;
        const id = chave(c.id);
        const relations = (c.relations || []).map(r => ({...r, cardId:chave(r.cardId)}));
        const own = {...c.own, comments:c.own.comments || []};
        tarefas.set(id, {...c, id, codigo:c.id, grupo:m.id, equipe:deEquipe(m) ? m.titulo : '',
          relations, own, activity:c.activity || [], tags:c.tags || []});
      }
    }
    for (const c of tarefas.values()) {
      const presa = c.relations.some(r => r.type === 'blockedBy' && tarefas.get(r.cardId)?.own.progress < 100);
      c.estado = c.section === 'concluido' ? 'Concluída' : c.section === 'bloqueado' ? 'Parada' : presa ? 'Bloqueada' :
        c.section === 'revisao' ? 'Em conferência' : c.section === 'fazendo' ? 'Em andamento' : 'A fazer';
    }

    if (mapas[0]?.id !== atual?.id || !times.some(m => m.id === equipe)) equipe = '';
    equipes = times;
    mapas = todos;
    cartoes = tarefas;
    const titulo = atual?.titulo || (camada ? 'Camada ' + camada : 'Nenhuma camada aberta');
    const [rotulo, ...nome] = titulo.split(' · ');
    document.body.dataset.camada = camada;
    document.title = ['Δ-11', titulo, dados.projeto].filter(Boolean).join(' · ');
    document.getElementById('projeto').textContent = dados.projeto || 'Projeto sem nome';
    document.querySelector('#camada-atual span').textContent = rotulo;
    document.querySelector('#camada-atual b').textContent = nome.join(' · ');
    if (filtros.hidden === Boolean(equipes.length)) {
      if (equipes.length) filtros.append(botaoTema);
      else voltar.before(botaoTema);
      filtros.hidden = !equipes.length;
    }
    desenhar();
    janela.atualizar(colunas, cartoes);
  }

  function faixa(tipo, icone, texto) {
    return h('div', {className:'aviso ' + tipo}, icone, texto);
  }

  function cartao(c) {
    const {text:titulo, owner:agente, due:prazo, progress:p} = c.own;
    if (!c.own.note) {
      return h('article', {className:'cartao', key:c.id, 'data-cartao':c.id},
        h('div', {className:'k-dentro sem-equipe'}, h('div', {className:'k-titulo'}, titulo)));
    }
    const fim = c.section === 'concluido';
    const atrasada = prazo && prazo < hoje && !fim;
    const data = prazo && prazo.slice(8, 10) + '/' + prazo.slice(5, 7);
    const aviso = fim ? faixa('pronta', sinais.concluido, c.estado) :
      c.estado === 'Parada' ? faixa('pausa', sinais.pausa, c.estado) :
      c.estado === 'Bloqueada' ? faixa('bloqueio', sinais.cadeado, c.estado) :
      atrasada ? faixa('vencida', sinais.relogio, 'Atrasada') : null;
    const motivo = c.own.note.match(/^TRAVADO: (.+)/)?.[1];
    const rotulo = [titulo, c.equipe && 'Equipe ' + c.equipe, c.estado, agente, p + '%', data && 'Prazo ' + data].filter(Boolean).join(' · ');
    const abrir = () => janela.abrir(c.id);
    return h('article', {
      key:c.id, 'data-cartao':c.id, className:fim ? 'cartao concluido' : 'cartao',
      role:'button', tabIndex:0, 'aria-haspopup':'dialog', 'aria-label':rotulo, onClick:abrir,
      onKeyDown(e) { if (!e.repeat && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); abrir(); } }
    }, aviso, h('div', {className:c.equipe ? 'k-dentro' : 'k-dentro sem-equipe'},
      c.equipe && h('div', {className:'k-mapa'}, h('span', null, 'Equipe ' + c.equipe)),
      h('div', {className:'k-titulo'}, titulo),
      c.tags.length ? h('div', {className:'k-tags'}, c.tags.map(t => h('span', {key:t}, '#' + t))) : null,
      motivo && h('div', {className:'k-motivo'}, motivo),
      agente && h('div', {className:'k-quem'},
        h('span', {className:'k-agente'}, sinais.agente, agente),
        h('span', {className:'k-papel'}, 'responsável'),
        h('span', {className:'d11-avatar', 'aria-hidden':true}, agente.slice(0, 2))),
      h('div', {className:'k-pe'},
        h('span', {className:'k-progresso', title:c.estado + ' · ' + p + '%'},
          h('span', {className:'trilho'}, h('i', {style:{width:p + '%'}})), h('span', null, p + '%')),
        data && h('span', {className:atrasada ? 'k-dado atrasado' : 'k-dado', title:atrasada ? 'Prazo vencido' : 'Prazo'},
          atrasada ? sinais.relogio : sinais.calendario, data))));
  }

  function avisoDoDono(m) {
    return h('div', {className:'d11-aviso', key:m.id},
      faixa('precisa', sinais.pergunta, m.id.startsWith('funcionalidade-') ? 'Equipe ' + m.titulo : m.titulo),
      h('p', null, m.aviso));
  }

  function coluna({id, name}) {
    const todos = Array.from(cartoes.values()).filter(c => c.section === id);
    const visiveis = todos.filter(c => !equipe || c.grupo === equipe);
    const avisos = id === 'bloqueado' ? mapas.filter(m => m.aviso && (!equipe || m.id === equipe)) : [];
    const vazio = todos.length ? 'Sem tarefas desta equipe' : id === 'bloqueado' ? 'Nenhuma decisão pendente' : 'Nenhuma tarefa ainda';
    const n = visiveis.length + avisos.length;
    return h('section', {key:id, className:'coluna', 'data-coluna':id, 'aria-label':name},
      h('div', {className:'c-cab'}, sinais[id], h('span', {className:'c-nome'}, name), h('span', {className:'c-num'}, n)),
      h('div', {className:'cartoes'}, avisos.map(avisoDoDono), visiveis.map(cartao),
        n ? null : h('div', {className:'vazia'}, vazio)));
  }

  function aba(id, nome, n) {
    return h('button', {type:'button', key:id, 'data-equipe':id, 'aria-pressed':equipe === id, title:nome,
      onClick(e) {
        equipe = id;
        e.currentTarget.scrollIntoView({block:'nearest', inline:'nearest'});
        desenhar();
      }}, h('span', {className:'nome'}, nome), h('span', {className:'n'}, n));
  }

  function desenhar() {
    barra.render(equipes.length ? [aba('', 'Todas as equipes', cartoes.size),
      ...equipes.map(m => aba(m.id, m.titulo, m.mapa.cards.length))] : null);
    quadro.render(h('div', {className:'colunas'}, colunas.map(coluna)));
  }

  botaoTema.addEventListener('click', () => {
    const escuro = document.documentElement.dataset.tema !== 'escuro';
    document.documentElement.dataset.tema = document.body.dataset.tema = escuro ? 'escuro' : 'claro';
    botaoTema.title = 'Trocar para a tela ' + (escuro ? 'clara' : 'escura');
    botaoTema.setAttribute('aria-label', botaoTema.title);
  });

  function reler() {
    const script = document.createElement('script');
    script.src = 'quadro-data.js?t=' + Date.now();
    script.onerror = () => {
      script.remove();
      situacao.textContent = ultimaLeitura ? 'Aguardando atualização. O quadro mostra a última leitura.' : 'Aguardando os dados do projeto.';
      situacao.hidden = false;
    };
    script.onload = () => {
      script.remove();
      const dados = window.QUADRO_DADOS;
      if (!Array.isArray(dados?.mapas)) return script.onerror();
      const dia = new Date().toLocaleDateString('sv-SE');
      const assinatura = JSON.stringify(dados);
      if (ultimaLeitura !== assinatura || hoje !== dia) {
        hoje = dia;
        lerDados(dados);
        ultimaLeitura = assinatura;
      }
      situacao.hidden = true;
    };
    document.head.append(script);
  }
  voltar.before(botaoTema);
  reler();
  setInterval(reler, 5000);
})();
