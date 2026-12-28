(function(){ 'use strict'; const __m = {};
__m['components/pecas/editor.js'] = {};
(function(exports){
// Controles da moldura, adaptados da amostra A6. A sessão e o salvamento pertencem a cada consumidor.
const instancias = new WeakMap()
const dias = ['D', 'S', 'T', 'Q', 'Q', 'S', 'S']
const mesFormato = new Intl.DateTimeFormat('pt-BR', { month: 'long', year: 'numeric' })
const diaFormato = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'full' })
const iso = (d) => [String(d.getFullYear()).padStart(4, '0'), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-')
const deIso = (s) => {
  const data = s ? new Date(s + 'T12:00:00') : new Date()
  return Number.isNaN(data.getTime()) ? new Date() : data
}
const dataBR = (s) => s ? s.split('-').reverse().join('/') : 'dd/mm/aaaa'
const normalizarHex = (s) => {
  if (typeof s !== 'string') return null
  const cor = s.trim().toLowerCase().replace(/^#?/, '#')
  return /^#[0-9a-f]{6}$/.test(cor) ? cor : null
}
const paleta = [
  ['Tinta', '#18181b'], ['Grafite', '#52525b'], ['Cinza', '#a1a1aa'], ['Cinza claro', '#e4e4e7'],
  ['Neve', '#fafafa'], ['Branco', '#ffffff'], ['Azul', '#2563eb'], ['Turquesa', '#0891b2'],
  ['Verde', '#16a34a'], ['Âmbar', '#eab308'], ['Laranja', '#ea580c'], ['Vermelho', '#dc2626']
]
const normalizar = (s) => String(s).normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase()
const limitar = (v, min, max) => Math.max(min, Math.min(v, max))

function pecasDoEditor(React) {
  if (instancias.has(React)) return instancias.get(React)
  const { createElement: h, useId, useLayoutEffect, useRef, useState } = React
  const icone = (d, props = {}) => h('svg', { width: 14, height: 14, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.7, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true, ...props }, h('path', { d }))
  const classe = (base, extra) => extra ? base + ' ' + extra : base

  function useJanela() {
    const id = useId()
    const origem = useRef(null)
    const [aberta, abrir] = useState(false)
    function fechar() {
      abrir(false)
      origem.current?.focus()
    }
    return { id, origem, aberta, abrir, fechar }
  }

  function Janela({ janela, nome, children, aoTeclar }) {
    const painel = useRef(null)
    useLayoutEffect(() => {
      const el = painel.current
      const origem = janela.origem.current
      const organizar = () => {
        const limite = document.documentElement.clientWidth
        const caixa = origem.getBoundingClientRect()
        const altura = el.offsetHeight
        el.style.left = Math.max(12, Math.min(caixa.left, limite - el.offsetWidth - 12)) + 'px'
        el.style.top = Math.max(12, caixa.bottom + 6 + altura <= window.innerHeight - 12
          ? caixa.bottom + 6
          : Math.min(caixa.top - altura - 6, window.innerHeight - altura - 12)) + 'px'
      }
      organizar()
      const vigia = typeof ResizeObserver === 'function' ? new ResizeObserver(organizar) : null
      vigia?.observe(el)
      window.addEventListener('resize', organizar)
      document.addEventListener('scroll', organizar, true)
      ;(el.querySelector('[data-foco]') || el).focus()
      return () => {
        vigia?.disconnect()
        window.removeEventListener('resize', organizar)
        document.removeEventListener('scroll', organizar, true)
      }
    }, [])
    function tecla(e) {
      e.stopPropagation()
      if (e.key === 'Escape') {
        e.preventDefault()
        janela.fechar()
      } else if (e.key === 'Tab') {
        const alvos = [...painel.current.querySelectorAll('button:not([disabled]):not([tabindex="-1"]),input:not([disabled]),[tabindex="0"]')]
        const i = alvos.indexOf(document.activeElement)
        if (alvos.length && (i < 0 || (e.shiftKey ? i === 0 : i === alvos.length - 1))) {
          e.preventDefault()
          alvos[e.shiftKey ? alvos.length - 1 : 0].focus()
        }
      } else {
        aoTeclar?.(e)
      }
    }
    const conteudo = h('div', { className: 're-fundo', onPointerDown: (e) => { e.stopPropagation(); if (e.target === e.currentTarget) { e.preventDefault(); janela.fechar() } }, onClick: (e) => e.stopPropagation() },
      h('section', { className: 're-janela', ref: painel, id: janela.id, role: 'dialog', 'aria-modal': true, 'aria-label': nome, tabIndex: -1, onKeyDown: tecla,
        onMouseDown: (e) => {
          const foco = e.target.closest('button,input,[tabindex]')
          if (!foco || foco === painel.current) e.preventDefault()
        } },
        h('header', { className: 're-topo' }, h('strong', null, nome), h('button', { type: 'button', 'aria-label': 'Fechar ' + nome, onClick: janela.fechar }, '×')),
        children))
    return window.ReactDOM?.createPortal ? window.ReactDOM.createPortal(conteudo, document.body) : conteudo
  }

  function Gatilho({ janela, nome, className, abrir, texto, simbolo, ...props }) {
    return h('button', { ...props, type: 'button', ref: janela.origem, className, 'aria-label': nome,
      'aria-expanded': janela.aberta, 'aria-haspopup': 'dialog', 'aria-controls': janela.aberta ? janela.id : undefined,
      onClick: abrir, onKeyDown: (e) => {
        if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(e.key)) {
          e.preventDefault()
          e.stopPropagation()
          abrir()
        }
      } }, texto, simbolo)
  }

  function Selecao({ opcoes, value, onChange, className, 'aria-label': nome, ...props }) {
    const janela = useJanela()
    const [busca, setBusca] = useState('')
    const [ativo, setAtivo] = useState(0)
    const lista = useRef(null)
    const visiveis = opcoes.filter((o) => normalizar(o.rotulo).includes(normalizar(busca)))
    const atual = opcoes.find((o) => String(o.valor) === String(value)) || opcoes[0]
    const escolhido = visiveis[ativo]
    useLayoutEffect(() => {
      lista.current?.querySelector('.re-atual')?.scrollIntoView?.({ block: 'nearest' })
    }, [ativo, busca, janela.aberta])
    function confirmar(o) {
      if (!o) return
      janela.fechar()
      if (String(o.valor) !== String(value)) onChange(o.valor)
    }
    function navegar(e) {
      if (e.target.tagName === 'BUTTON') return
      const naBusca = e.target.tagName === 'INPUT'
      const destino = { ArrowDown: ativo + 1, ArrowUp: ativo - 1, Home: 0, End: visiveis.length - 1 }[e.key]
      if (destino !== undefined && !(naBusca && ['Home', 'End'].includes(e.key))) {
        e.preventDefault()
        if (naBusca) lista.current.focus()
        setAtivo(limitar(destino, 0, Math.max(0, visiveis.length - 1)))
      } else if (e.key === 'Enter' || (e.key === ' ' && e.target === lista.current)) {
        e.preventDefault()
        confirmar(escolhido)
      }
    }
    return h(React.Fragment, null,
      h(Gatilho, { ...props, janela, nome, 'aria-description': atual?.rotulo, className: classe('re-campo re-selecao', className),
        abrir: () => { setBusca(''); setAtivo(Math.max(0, opcoes.indexOf(atual))); janela.abrir(true) },
        texto: h('span', null, atual?.rotulo), simbolo: icone('m6 9 6 6 6-6') }),
      janela.aberta && h(Janela, { janela, nome, aoTeclar: navegar },
        opcoes.length > 10 && h('div', { className: 're-busca' },
          h('input', { type: 'text', 'aria-label': 'Buscar opções', placeholder: 'Buscar opções', 'data-foco': '', value: busca,
            onChange: (e) => { setBusca(e.target.value); setAtivo(0) } }),
          busca && h('button', { type: 'button', 'aria-label': 'Limpar busca', onClick: () => { setBusca(''); setAtivo(0); lista.current.parentNode.querySelector('input').focus() } }, '×')),
        h('div', { className: 're-opcoes', role: 'listbox', 'aria-label': nome, ref: lista, tabIndex: 0,
          'data-foco': opcoes.length <= 10 ? '' : undefined, 'aria-activedescendant': escolhido ? janela.id + '-' + ativo : undefined },
          visiveis.map((o, i) => h('div', { key: i, id: janela.id + '-' + i, role: 'option', className: i === ativo ? 're-atual' : undefined,
            'aria-selected': o === atual && String(o.valor) === String(value), 'aria-label': o.rotulo, onClick: () => confirmar(o) },
            h('span', null, o.rotulo), o === atual && String(o.valor) === String(value) && h('span', { 'aria-hidden': true }, '✓')))),
        !visiveis.length && h('p', { role: 'status' }, 'Nenhuma opção')))
  }

  function Data({ value = '', onChange, className, 'aria-label': nome, ...props }) {
    const janela = useJanela()
    const [dia, setDia] = useState(deIso(value))
    const refDia = useRef(null)
    const refocarDia = useRef(false)
    const ano = dia.getFullYear()
    const mes = dia.getMonth()
    const inicio = new Date(ano, mes, 1, 12).getDay()
    const total = new Date(ano, mes + 1, 0, 12).getDate()
    function mudarMes(delta) {
      const alvo = new Date(ano, mes + delta, 1, 12)
      alvo.setDate(Math.min(dia.getDate(), new Date(alvo.getFullYear(), alvo.getMonth() + 1, 0, 12).getDate()))
      setDia(alvo)
    }
    function confirmar(valor) {
      janela.fechar()
      if (valor !== value) onChange(valor)
    }
    useLayoutEffect(() => {
      if (janela.aberta && refocarDia.current) refDia.current?.focus()
      refocarDia.current = false
    }, [dia, janela.aberta])
    function navegar(e) {
      if (!e.target.hasAttribute('data-dia')) return
      const salto = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[e.key]
      if (salto !== undefined) {
        e.preventDefault()
        refocarDia.current = true
        setDia(new Date(ano, mes, dia.getDate() + salto, 12))
      } else if (e.key === 'PageUp' || e.key === 'PageDown') {
        e.preventDefault()
        refocarDia.current = true
        mudarMes(e.key === 'PageUp' ? -1 : 1)
      }
    }
    return h(React.Fragment, null,
      h(Gatilho, { ...props, janela, nome, className: classe('re-campo re-data', className),
        'aria-label': nome, 'aria-description': value ? diaFormato.format(deIso(value)) : 'Sem data',
        abrir: () => { setDia(deIso(value)); janela.abrir(true) }, texto: dataBR(value),
        simbolo: icone('M5 5h14v15H5zM5 9h14M8 3v4m8-4v4') }),
      janela.aberta && h(Janela, { janela, nome, aoTeclar: navegar },
        h('div', { className: 're-mes' },
          h('button', { type: 'button', 'aria-label': 'Mês anterior', onClick: () => mudarMes(-1) }, '‹'),
          h('strong', { 'aria-live': 'polite' }, mesFormato.format(dia)),
          h('button', { type: 'button', 'aria-label': 'Próximo mês', onClick: () => mudarMes(1) }, '›')),
        h('div', { className: 're-grade' },
          dias.map((d, i) => h('span', { key: 'dia' + i, 'aria-hidden': true }, d)),
          Array.from({ length: inicio }, (_, i) => h('span', { key: 'v' + i, 'aria-hidden': true })),
          Array.from({ length: total }, (_, i) => {
            const data = new Date(ano, mes, i + 1, 12)
            const ativa = i + 1 === dia.getDate()
            return h('button', { key: i, type: 'button', tabIndex: ativa ? 0 : -1, ref: ativa ? refDia : undefined,
              'data-dia': '', 'data-foco': ativa ? '' : undefined, 'aria-label': diaFormato.format(data),
              'aria-pressed': value === iso(data), onClick: () => confirmar(iso(data)) }, i + 1)
          })),
        h('div', { className: 're-acoes' }, h('button', { type: 'button', onClick: () => confirmar('') }, 'Limpar'))))
  }

  function Cor({ value, onChange, className, 'aria-label': nome = 'Outra cor', ...props }) {
    const janela = useJanela()
    const [hex, setHex] = useState('')
    const [erro, setErro] = useState(false)
    const campo = useRef(null)
    const cor = normalizarHex(hex)
    const salva = normalizarHex(value)
    function aplicar() {
      if (!cor) {
        setErro(true)
        campo.current?.focus()
        return
      }
      janela.fechar()
      onChange(cor)
    }
    return h(React.Fragment, null,
      h(Gatilho, { ...props, janela, nome, className: classe('re-cor', className),
        abrir: () => { setHex(salva || '#18181b'); setErro(false); janela.abrir(true) }, texto: '+' }),
      janela.aberta && h(Janela, { janela, nome, aoTeclar: (e) => {
        if (e.key === 'Enter' && e.target.tagName === 'INPUT') { e.preventDefault(); aplicar() }
      } },
        h('div', { className: 're-paleta' }, paleta.map(([rotulo, c]) => h('button', { key: c, type: 'button', 'aria-label': rotulo + ' ' + c,
          'aria-pressed': cor === c, onClick: () => { setHex(c); setErro(false) } },
          h('span', { style: { background: c } }, cor === c ? '✓' : '')))),
        h('div', { className: 're-codigo' },
          h('span', { 'aria-label': cor ? 'Prévia: ' + cor : 'Prévia', style: { background: cor || salva || value } }),
          h('input', { ref: campo, 'aria-label': 'Código hexadecimal', 'data-foco': '', spellCheck: false, value: hex, 'aria-invalid': erro || undefined,
            'aria-describedby': erro ? janela.id + '-erro' : undefined,
            onChange: (e) => { setHex(e.target.value); setErro(false) } })),
        erro && h('p', { role: 'alert', id: janela.id + '-erro', className: 're-erro' }, 'Use seis dígitos de 0 a 9 ou de A a F.'),
        h('div', { className: 're-acoes' },
          h('button', { type: 'button', onClick: janela.fechar }, 'Cancelar'),
          h('button', { type: 'button', className: 're-principal', onClick: aplicar }, 'Aplicar'))))
  }

  const Marcar = React.forwardRef(function Marcar({ checked, misto, onChange, onKeyDown, className, ...props }, ref) {
    return h('button', { ...props, ref, type: 'button', role: 'checkbox', className: classe('re-marcar', className),
      'aria-checked': misto ? 'mixed' : !!checked, onClick: () => onChange(!checked),
      onKeyDown: (e) => {
        if (e.key === ' ' || e.key === 'Enter') e.stopPropagation()
        onKeyDown?.(e)
        if (e.key === 'Enter' && !e.defaultPrevented) {
          e.preventDefault()
          e.currentTarget.form?.requestSubmit()
        }
      } },
      h('span', { 'aria-hidden': true }, misto ? '−' : checked ? '✓' : ''))
  })

  function Deslizante({ value, min = 0, max = 100, step = 1, unidade = '', onChange, disabled, className, style, ...props }) {
    min = Number(min)
    max = Number(max)
    step = Number(step)
    const arrasto = useRef(null)
    const [previa, setPrevia] = useState(null)
    const atual = limitar(previa ?? Number(value), min, max)
    const fracao = max > min ? (atual - min) / (max - min) : 0
    const arredondar = (v) => limitar(Number((min + Math.round((v - min) / step) * step).toFixed(10)), min, max)
    function posicao(e) {
      const caixa = e.currentTarget.getBoundingClientRect()
      return arredondar(min + limitar((e.clientX - caixa.left - 8) / Math.max(1, caixa.width - 16), 0, 1) * (max - min))
    }
    function terminar(e, confirmar) {
      const id = arrasto.current
      if (id == null) return
      arrasto.current = null
      setPrevia(null)
      if (e.currentTarget.hasPointerCapture?.(id)) e.currentTarget.releasePointerCapture(id)
      if (confirmar) {
        const v = posicao(e)
        if (v !== Number(value)) onChange(String(v))
      }
    }
    function tecla(e) {
      if (e.key === 'Escape' && arrasto.current != null) {
        e.preventDefault()
        e.stopPropagation()
        terminar(e, false)
        return
      }
      const destinos = { Home: min, End: max, ArrowLeft: atual - step, ArrowDown: atual - step, ArrowRight: atual + step, ArrowUp: atual + step }
      if (disabled || !(e.key in destinos)) return
      e.preventDefault()
      e.stopPropagation()
      const v = arredondar(destinos[e.key])
      if (v !== Number(value)) onChange(String(v))
    }
    return h('div', { ...props, role: 'slider', className: classe('re-deslizante', className), tabIndex: disabled ? -1 : 0,
      'aria-disabled': disabled || undefined, 'aria-valuemin': min, 'aria-valuemax': max, 'aria-valuenow': atual,
      'aria-valuetext': unidade ? atual + unidade : undefined, style: { ...style, '--re-fracao': fracao, '--re-progresso': (fracao * 100) + '%' },
      onKeyDown: tecla,
      onPointerDown: (e) => {
        if (disabled || e.button !== 0 || arrasto.current != null) return
        e.preventDefault()
        e.stopPropagation()
        e.currentTarget.focus()
        arrasto.current = e.pointerId
        e.currentTarget.setPointerCapture?.(e.pointerId)
        setPrevia(posicao(e))
      },
      onPointerMove: (e) => { if (arrasto.current === e.pointerId) setPrevia(posicao(e)) },
      onPointerUp: (e) => { if (arrasto.current === e.pointerId) terminar(e, true) },
      onPointerCancel: (e) => { if (arrasto.current === e.pointerId) terminar(e, false) },
      onLostPointerCapture: (e) => { if (arrasto.current === e.pointerId) terminar(e, false) } },
      h('span', { 'aria-hidden': true }))
  }

  function Arquivo({ accept, multiple, onChange, disabled, children, className, ...props }) {
    const entrada = useRef(null)
    const botao = useRef(null)
    useLayoutEffect(() => {
      const campo = entrada.current
      const devolverFoco = () => botao.current?.focus()
      campo.addEventListener('cancel', devolverFoco)
      return () => campo.removeEventListener('cancel', devolverFoco)
    }, [])
    return h(React.Fragment, null,
      h('button', { ...props, type: 'button', disabled, ref: botao, className: classe('re-arquivo', className), onClick: () => entrada.current.click() },
        children?.length ? children : [icone('M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5 5-5-5M12 3v10', { key: 'icone' }), 'Escolher arquivo']),
      h('input', { type: 'file', hidden: true, accept, multiple, disabled, ref: entrada,
        onChange: (e) => {
          const campo = e.currentTarget
          try {
            if (campo.files.length) onChange(e)
          } finally {
            campo.value = ''
            botao.current?.focus()
          }
        } }))
  }

  function Sugestoes({ opcoes, defaultValue, aoConfirmar, onKeyDown, 'aria-label': nome, ...props }) {
    const [valor, setValor] = useState(defaultValue || '')
    const ultimoConfirmado = useRef((defaultValue || '').trim())
    const [aberta, setAberta] = useState(false)
    const [ativa, setAtiva] = useState(-1)
    const id = useId()
    const input = useRef(null)
    const lista = useRef(null)
    const visiveis = opcoes.filter((o) => normalizar(o).includes(normalizar(valor)))
    const mostrar = aberta && !!visiveis.length
    useLayoutEffect(() => {
      lista.current?.querySelector('.re-atual')?.scrollIntoView?.({ block: 'nearest' })
    }, [ativa])
    function confirmar(texto) {
      const final = texto.trim()
      if (final !== ultimoConfirmado.current) {
        ultimoConfirmado.current = final
        aoConfirmar(final)
      }
    }
    function escolher(texto) {
      setValor(texto)
      confirmar(texto)
      input.current.focus()
      setAberta(false)
      setAtiva(-1)
    }
    return h('div', { className: 're-sugestoes' },
      h('input', { ...props, ref: input, type: 'text', role: 'combobox', 'aria-autocomplete': 'list', 'aria-label': nome,
        'aria-expanded': mostrar, 'aria-controls': mostrar ? id : undefined, 'aria-activedescendant': mostrar && ativa >= 0 ? id + '-' + ativa : undefined,
        value: valor, onFocus: () => setAberta(true), onChange: (e) => { setValor(e.target.value); setAtiva(-1); setAberta(true) },
        onBlur: (e) => { setAberta(false); setAtiva(-1); confirmar(e.target.value) },
        onKeyDown: (e) => {
          if (e.key === 'Escape' && mostrar) { e.stopPropagation(); e.preventDefault(); setAberta(false) }
          else if (['ArrowDown', 'ArrowUp'].includes(e.key) && visiveis.length) {
            e.stopPropagation()
            e.preventDefault()
            setAberta(true)
            setAtiva(limitar(ativa + (e.key === 'ArrowDown' ? 1 : -1), 0, visiveis.length - 1))
          } else if (e.key === 'Enter' && mostrar && ativa >= 0) {
            e.preventDefault()
            e.stopPropagation()
            escolher(visiveis[ativa])
          } else onKeyDown?.(e)
        } }),
      mostrar && h('div', { className: 're-opcoes', role: 'listbox', 'aria-label': nome, id, ref: lista },
        visiveis.map((o, i) => h('div', { key: o, id: id + '-' + i, role: 'option', 'aria-selected': ativa === i,
          className: ativa === i ? 're-atual' : undefined, onPointerDown: (e) => e.preventDefault(), onClick: (e) => { e.preventDefault(); escolher(o) } }, o))))
  }

  function EscolhaUnica({ 'aria-label': rotulo, className, opcoes, value, onChange }) {
    function focarOpcao(alvo) {
      alvo.focus({ preventScroll: true })
      alvo.scrollIntoView({ block: 'nearest', inline: 'nearest' })
    }

    function aoTeclar(e, indice) {
      let destino
      switch (e.key) {
        case 'Home': destino = 0; break
        case 'End': destino = opcoes.length - 1; break
        case 'ArrowLeft':
        case 'ArrowUp': destino = (indice + opcoes.length - 1) % opcoes.length; break
        case 'ArrowRight':
        case 'ArrowDown': destino = (indice + 1) % opcoes.length; break
        default: return
      }

      e.preventDefault()
      focarOpcao(e.currentTarget.parentElement.children[destino])
      if (opcoes[destino].valor !== value) onChange(opcoes[destino].valor)
    }

    return h('div', { className, role: 'radiogroup', 'aria-label': rotulo },
      opcoes.map(({ valor, rotulo }, indice) => {
        const marcada = valor === value
        return h('button', {
          key: valor, type: 'button', role: 'radio', 'aria-checked': marcada, tabIndex: marcada ? 0 : -1,
          onKeyDown: (e) => aoTeclar(e, indice),
          onClick: (e) => {
            if (e.detail === 0) focarOpcao(e.currentTarget)
            else e.currentTarget.focus({ preventScroll: true })
            if (!marcada) onChange(valor)
          }
        }, rotulo)
      }))
  }

  const pecas = { Selecao, Data, Cor, Marcar, Deslizante, Arquivo, Sugestoes, EscolhaUnica }
  instancias.set(React, pecas)
  return pecas
}

Object.defineProperty(exports,'pecasDoEditor',{enumerable:true,get:()=>pecasDoEditor});

})(__m['components/pecas/editor.js']);
__m['lib/styles.js'] = {};
(function(exports){
// Estilos visuais do mapa. Cada estilo é um pacote completo: fundo, linhas, caixas, texto, cores por tipo.
// Um estilo do mapa pode ser um id (string) ou { base: id, ...ajustes }.
const FONTS = {
  geist: { label: 'Geist', css: "'Geist', system-ui, sans-serif" },
  inter: { label: 'Inter Tight', css: "'Inter Tight', 'Geist', system-ui, sans-serif" },
  work: { label: 'Work Sans', css: "'Work Sans', 'Geist', system-ui, sans-serif" },
  nunito: { label: 'Nunito', css: "'Nunito', 'Geist', system-ui, sans-serif" },
  grotesk: { label: 'Space Grotesk', css: "'Space Grotesk', 'Geist', system-ui, sans-serif" },
  serif: { label: 'Source Serif', css: "'Source Serif 4', Georgia, serif" },
  lora: { label: 'Lora', css: "'Lora', Georgia, serif" },
  playfair: { label: 'Playfair Display', css: "'Playfair Display', Georgia, serif" },
  mono: { label: 'Geist Mono', css: "'Geist Mono', ui-monospace, monospace" },
  jet: { label: 'JetBrains Mono', css: "'JetBrains Mono', ui-monospace, monospace" },
  caveat: { label: 'Caveat', css: "'Caveat', cursive" },
  bangers: { label: 'Bangers', css: "'Bangers', Impact, sans-serif" },
  quill: { label: 'Homemade Apple', css: "'Homemade Apple', cursive" },
  kalam: { label: 'Kalam', css: "'Kalam', cursive" },
  patrick: { label: 'Patrick Hand', css: "'Patrick Hand', cursive" },
  marker: { label: 'Permanent Marker', css: "'Permanent Marker', cursive" },
  amatic: { label: 'Amatic SC', css: "'Amatic SC', cursive" },
};
const FONT_LINK = 'https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600;700&family=Work+Sans:wght@400;500;600&family=Nunito:wght@500;600;700;800&family=Space+Grotesk:wght@500;700&family=Source+Serif+4:ital,wght@0,400;0,600;1,400&family=Lora:wght@400;600&family=Playfair+Display:wght@600;800&family=JetBrains+Mono:wght@400;600&family=Caveat:wght@500;700&family=Bangers&family=Homemade+Apple&family=Kalam:wght@400;700&family=Patrick+Hand&family=Permanent+Marker&family=Amatic+SC:wght@400;700&display=swap';

// Campos:
// bg { color, pattern: none|dots|grid|lines|paper|noise|blueprint, patternColor }
// line { mode: mono|branch|node, color, width, taper, shape: curve|straight|ortho|hand, dash, glow, tip }
// box { fill: solid|outline|none|underline|highlight, radius, border, borderStyle: solid|double|hand|dashed, shadow: none|soft|hard|glow, textAlign }
// text { font, size, weight, caps, color, muted }
// root { bg, fg, radius, font, size, shape: box|pill|circle|none }
// types { on: bool, step, example, proof, substep }  (cores de tipo)
// palette [..] cores por galho quando line.mode==='branch'
const PAL_VIVID = ['oklch(0.6 0.18 257)', 'oklch(0.64 0.17 35)', 'oklch(0.6 0.15 155)', 'oklch(0.58 0.18 305)', 'oklch(0.7 0.15 75)', 'oklch(0.6 0.12 205)'];
const PAL_PASTEL = ['oklch(0.82 0.08 300)', 'oklch(0.85 0.08 40)', 'oklch(0.85 0.08 160)', 'oklch(0.85 0.07 230)', 'oklch(0.88 0.08 90)', 'oklch(0.84 0.08 350)'];
const PAL_NEON = ['oklch(0.85 0.17 195)', 'oklch(0.72 0.28 330)', 'oklch(0.9 0.2 110)', 'oklch(0.75 0.2 40)', 'oklch(0.75 0.18 280)', 'oklch(0.88 0.17 150)'];
const PAL_JUNGLE = ['oklch(0.5 0.12 150)', 'oklch(0.55 0.1 70)', 'oklch(0.45 0.08 190)', 'oklch(0.6 0.12 110)', 'oklch(0.5 0.1 40)', 'oklch(0.55 0.08 130)'];
const PAL_MARKER = ['oklch(0.92 0.16 100)', 'oklch(0.88 0.12 350)', 'oklch(0.9 0.13 150)', 'oklch(0.88 0.1 230)', 'oklch(0.9 0.13 60)', 'oklch(0.88 0.1 300)'];
const PAL_PAPERCUT = ['oklch(0.72 0.18 30)', 'oklch(0.78 0.16 80)', 'oklch(0.7 0.15 150)', 'oklch(0.68 0.14 250)', 'oklch(0.7 0.16 330)', 'oklch(0.75 0.14 190)'];

// O vermelho da seleção (o dono, 2026-12-02): a marca de seleção dentro do mapa é vermelha em todo estilo,
// e o `ui.sel` guardado no `visual` de um mapa não vale para ela (.delta-11/experiencia/sistema.md).
// Três tons do mesmo vermelho, cada um com 3:1 ou mais sobre o fundo em que entra:
// claro, nos fundos claros; escuro, nos escuros (Blueprint, Quadro negro, Neon, Retrô terminal, Slide escuro);
// meio, no meio-tom (o papel pardo do Mural de cartolina e do Recreio).
const SELECAO = { claro: 'oklch(0.55 0.21 27)', escuro: 'oklch(0.72 0.18 25)', meio: 'oklch(0.45 0.19 27)' };
function corDaSelecao(S) {
  const lb = lumOf(S && S.bg ? S.bg.color : null);
  if (lb == null) return SELECAO.claro;
  const ordem = lb < 0.18 ? [SELECAO.escuro, SELECAO.claro, SELECAO.meio] : [SELECAO.claro, SELECAO.meio, SELECAO.escuro];
  const lido = ordem.find((c) => contrast(lb, lumOf(c)) >= 3);
  if (lido) return lido;
  return ordem.reduce((a, c) => (contrast(lb, lumOf(c)) > contrast(lb, lumOf(a)) ? c : a));
}

const base = (o) => ({
  bg: { color: '#fafafa', pattern: 'dots', patternColor: '#dcdce0', ...o.bg },
  line: { mode: 'mono', color: '#a1a1aa', width: 1.5, taper: true, shape: 'curve', dash: false, glow: false, tip: 'none', ...o.line },
  box: { fill: 'solid', bgColor: '#ffffff', radius: 10, border: 1, borderColor: '#d4d4d8', borderStyle: 'solid', shadow: 'soft', fit: ['none', 'underline', 'highlight', 'watercolor'].includes((o.box || {}).fill), ...o.box },
  text: { font: 'geist', size: 14, weight: 400, caps: false, color: '#18181b', muted: '#71717a', font1: null, size1: null, weight1: null, ...o.text },
  root: { bg: '#18181b', fg: '#fafafa', radius: 22, font: null, size: 17, weight: 600, shape: 'box', ...o.root },
  types: { on: false, step: 'oklch(0.96 0.026 250)', stepBd: 'oklch(0.86 0.06 252)', stepFg: 'oklch(0.45 0.17 257)', example: 'oklch(0.975 0.055 95)', exampleBd: 'oklch(0.88 0.1 92)', proof: 'oklch(0.965 0.04 155)', proofBd: 'oklch(0.85 0.08 155)', substep: '#f4f4f5', ...o.types },
  ind: { stepNo: true, icons: true, aiDots: true, counts: true, ...o.ind },
  palette: o.palette || PAL_VIVID,
  ui: { sel: SELECAO.claro, dark: false, ...o.ui },
  family: o.family || 'clean', // clean | paint | chalk | terminal | comic | brutal | paper | neon | notebook | ink
  badge: { kind: 'block', ...o.badge }, // block | circle | hand | mono | stamp | pill | bracket
});

const STYLES = {
  grafite: { label: 'Grafite', tribe: 'Sério e direto', ...base({ line: { shape: 'curve', width: 1.5, taper: true }, family: 'clean', badge: { kind: 'block' },}) },
  colorido: { label: 'Colorido', tribe: 'Uma cor por galho', ...base({ family: 'clean', badge: { kind: 'block' }, line: { mode: 'branch', shape: 'curve', width: 2.2, taper: true }, box: { border: 2, borderColor: 'branch', radius: 12 }, types: { on: true }, root: { shape: 'box' } }) },
  corporativo: { label: 'Corporativo', tribe: 'Empresa, MBA, gestão', ...base({ family: 'clean', badge: { kind: 'block' }, bg: { color: '#f5f6f8', pattern: 'none' }, line: { color: '#94a3b8', shape: 'round', width: 1.5, taper: false }, box: { radius: 3, border: 1, borderColor: '#cbd5e1', shadow: 'none' }, text: { font: 'inter', color: '#0f172a', muted: '#64748b' }, root: { bg: '#1e3a5f', fg: '#fff', radius: 4, weight: 700 }, types: { on: true, step: '#e8eef6', stepBd: '#b8c7dc', stepFg: '#1e3a5f', example: '#fff8e1', exampleBd: '#e7d9a8', proof: '#e8f5ec', proofBd: '#b4d8bf' } }) },
  editorial: { label: 'Editorial', tribe: 'Jornal, newsletter, thread', ...base({ family: 'ink', badge: { kind: 'circle' }, bg: { color: '#fdfcfa', pattern: 'none' }, line: { color: '#111', shape: 'straight', width: 1, taper: false, tip: 'dot' }, box: { fill: 'underline', radius: 0, border: 0, shadow: 'none' }, text: { font: 'serif', size: 15, color: '#111', muted: '#666' }, root: { bg: 'transparent', fg: '#111', radius: 0, font: 'playfair', size: 30, weight: 800, shape: 'none' }, types: { on: false }, palette: ['#c8102e', '#111', '#c8102e', '#111', '#c8102e', '#111'] }) },
  blueprint: { label: 'Blueprint', tribe: 'Engenharia e arquitetura', ...base({ family: 'terminal', badge: { kind: 'bracket' }, bg: { color: '#16407a', pattern: 'blueprint', patternColor: 'rgba(255,255,255,.14)' }, line: { color: 'rgba(255, 255, 255, .85)', shape: 'ortho', width: 1.2, taper: false, tip: 'dot' }, box: { fill: 'outline', bgColor: 'rgba(22,64,122,.6)', radius: 0, border: 1, borderColor: 'rgba(255,255,255,.9)', shadow: 'none' }, text: { font: 'jet', size: 13, color: '#fff', muted: 'rgba(255,255,255,.6)' }, root: { bg: '#fff', fg: '#16407a', radius: 0, font: 'jet', size: 16, weight: 700 }, ui: { sel: '#ffd166', dark: true } }) },
  tinta: { label: 'Livro', tribe: 'Leitura, resumo, fichamento', ...base({ family: 'ink', badge: { kind: 'circle' }, bg: { color: '#f6f1e7', pattern: 'paper', patternColor: 'rgba(90,70,40,.08)' }, line: { color: '#2b2622', shape: 's', width: 1, taper: false }, box: { fill: 'underline', radius: 0, border: 0, shadow: 'none' }, text: { font: 'serif', size: 15, color: '#2b2622', muted: '#7a6f63' }, root: { bg: 'transparent', fg: '#2b2622', radius: 0, font: 'serif', size: 26, weight: 600, shape: 'none' } }) },
  pena: { label: 'Papel e pena', tribe: 'Cartas, diário, história', ...base({ family: 'quill', badge: { kind: 'circle' }, bg: { color: '#e9dcc2', pattern: 'paper', patternColor: 'rgba(110,80,40,.16)' }, line: { color: '#3a2a1a', shape: 'quill', width: 2.4, taper: false, tip: 'none' }, box: { fill: 'none', radius: 0, border: 0, shadow: 'none' }, text: { font: 'quill', size: 16, weight: 400, color: '#3a2a1a', muted: 'rgba(58,42,26,.6)' }, root: { bg: 'transparent', fg: '#3a2a1a', radius: 0, font: 'quill', size: 24, weight: 400, shape: 'none' }, palette: ['#3a2a1a', '#7a1f1f', '#3a2a1a', '#7a1f1f', '#3a2a1a', '#7a1f1f'] }) },
  rabisco: { label: 'Rabisco', tribe: 'Bullet journal, brainstorm no papel', ...base({ family: 'doodle', badge: { kind: 'hand' }, bg: { color: '#fafcff', pattern: 'squared', patternColor: 'rgba(120,170,220,.32)' }, line: { mode: 'branch', shape: 'curve', width: 2.2, taper: false, tip: 'none' }, box: { fill: 'doodle', radius: 14, border: 2, borderColor: 'branch', shadow: 'none' }, text: { font: 'patrick', size: 18, weight: 400, color: '#1f1f1f', muted: '#6b6b6b' }, root: { bg: 'transparent', fg: '#1f1f1f', radius: 999, font: 'marker', size: 23, weight: 400, shape: 'circle' }, palette: ['#4fb3e0', '#f28c28', '#8e5bb5', '#2fa87a', '#a8c93a', '#e5407a', '#3d4fa0'], ui: { sel: '#e8552e' } }) },
  sketchnote: { label: 'Sketchnote', tribe: 'Anotações visuais, aula, palestra', ...base({ family: 'sketch', badge: { kind: 'caps' }, bg: { color: '#fbf6df', pattern: 'ruled', patternColor: 'rgba(120,110,90,.28)' }, line: { mode: 'fixed', color: '#2a2a2a', shape: 'fatarrow', width: 1.6, taper: false, tip: 'arrow' }, box: { fill: 'sketch', radius: 2, border: 1.6, borderColor: '#2a2a2a', shadow: 'none' }, text: { font: 'amatic', size: 24, weight: 400, color: '#2a2a2a', muted: '#6b665a', caps: true }, root: { bg: '#e0568c', fg: '#2a2a2a', radius: 999, font: 'amatic', size: 34, weight: 700, shape: 'oval' }, palette: ['#f6c343', '#9fd8dd', '#f4a48f', '#b8dfa6', '#c9b6e4', '#f7d49c'], ui: { sel: '#e0568c' } }) },
  caderno: { label: 'Caderno', tribe: 'Escola, vestibular, study', ...base({ family: 'notebook', badge: { kind: 'hand' }, bg: { color: '#fbfaf5', pattern: 'lines', patternColor: '#cfd8e6' }, line: { mode: 'branch', shape: 'hand', width: 2, taper: false }, box: { fill: 'highlight', radius: 4, border: 0, shadow: 'none' }, text: { font: 'caveat', size: 20, weight: 500, color: '#1f2a44' }, root: { bg: 'transparent', fg: '#1f2a44', radius: 0, font: 'caveat', size: 34, weight: 700, shape: 'none' }, palette: PAL_MARKER }) },
  lousa: { label: 'Quadro negro', tribe: 'Professores e explicadores', ...base({ family: 'chalk', badge: { kind: 'hand' }, bg: { color: '#2f4a3e', pattern: 'noise', patternColor: 'rgba(255,255,255,.06)' }, line: { color: 'rgba(255, 255, 255, .75)', shape: 'hand', width: 2, dash: true, taper: false }, box: { fill: 'none', radius: 0, border: 0, shadow: 'none' }, text: { font: 'caveat', size: 21, weight: 500, color: '#f4f1e6', muted: 'rgba(244,241,230,.6)' }, root: { bg: 'transparent', fg: '#fff', radius: 0, font: 'caveat', size: 36, weight: 700, shape: 'none' }, ui: { sel: '#ffd166', dark: true } }) },
  brutalista: { label: 'Brutalista', tribe: 'Designers e devs', ...base({ family: 'brutal', badge: { kind: 'block' }, bg: { color: '#ffffff', pattern: 'none' }, line: { color: '#000', shape: 'elbow', width: 3, taper: false }, box: { fill: 'solid', bgColor: '#fff', radius: 0, border: 3, borderColor: '#000', shadow: 'hard' }, text: { font: 'grotesk', size: 14, weight: 700, caps: true, color: '#000', muted: '#333' }, root: { bg: '#000', fg: '#fff', radius: 0, font: 'grotesk', size: 20, weight: 700 }, palette: ['#ff3b3b', '#ffd400', '#2d6bff', '#00c46a', '#ff7a00', '#b300ff'] }) },
  neon: { label: 'Neon', tribe: 'Gamers, tech, cyberpunk', ...base({ family: 'neon', badge: { kind: 'pill' }, bg: { color: '#0b0b14', pattern: 'grid', patternColor: 'rgba(120,80,255,.16)' }, line: { mode: 'branch', shape: 'round', width: 1.6, glow: true, taper: false }, box: { fill: 'outline', bgColor: 'rgba(11,11,20,.85)', radius: 6, border: 1.5, borderColor: 'branch', shadow: 'glow' }, text: { font: 'grotesk', size: 14, weight: 500, color: '#f2f2ff', muted: 'rgba(242,242,255,.55)' }, root: { bg: 'transparent', fg: '#fff', radius: 6, font: 'grotesk', size: 20, weight: 700, shape: 'box' }, palette: PAL_NEON, ui: { sel: '#ffffff', dark: true } }) },
  terminal: { label: 'Retrô terminal', tribe: 'Devs e sysadmins', ...base({ family: 'terminal', badge: { kind: 'bracket' }, bg: { color: '#050805', pattern: 'none' }, line: { color: '#33ff66', shape: 'ortho', width: 1, taper: false }, box: { fill: 'outline', bgColor: '#050805', radius: 0, border: 1, borderColor: '#33ff66', borderStyle: 'dashed', shadow: 'none' }, text: { font: 'jet', size: 13, color: '#33ff66', muted: 'rgba(51,255,102,.55)' }, root: { bg: '#33ff66', fg: '#050805', radius: 0, font: 'jet', size: 15, weight: 700 }, ui: { sel: '#ffff66', dark: true } }) },
  pastel: { label: 'Pastel suave', tribe: 'Planner, bullet journal', ...base({ family: 'clean', badge: { kind: 'pill' }, bg: { color: '#fbf8f6', pattern: 'none' }, line: { mode: 'branch', shape: 'curve', width: 2.5, taper: true }, box: { fill: 'solid', bgColor: 'branch', radius: 18, border: 0, shadow: 'soft' }, text: { font: 'nunito', size: 14, weight: 600, color: '#3d3a4a', muted: '#8a8697' }, root: { bg: '#3d3a4a', fg: '#fff', radius: 30, font: 'nunito', weight: 800 }, palette: PAL_PASTEL }) },
  aquarela: { label: 'Aquarela', tribe: 'Artistas e Pinterest', ...base({ family: 'paint', badge: { kind: 'hand' }, bg: { color: '#fbf7f0', pattern: 'paper', patternColor: 'rgba(120,90,60,.07)' }, line: { color: 'rgba(70, 60, 50, .55)', shape: 'hand', width: 1.4, taper: true }, box: { fill: 'watercolor', radius: 14, border: 0, shadow: 'none' }, text: { font: 'caveat', size: 19, weight: 500, color: '#3a3532', muted: '#8b837c', font1: 'lora', size1: 15, weight1: 500 }, root: { bg: 'transparent', fg: '#3a3532', radius: 0, font: 'lora', size: 28, weight: 600, shape: 'none' }, palette: ['oklch(0.85 0.1 300)', 'oklch(0.87 0.1 40)', 'oklch(0.86 0.09 160)', 'oklch(0.86 0.09 230)', 'oklch(0.9 0.1 90)', 'oklch(0.86 0.1 350)'] }) },
  recorte: { label: 'Mural de cartolina', tribe: 'Escola e material didático', ...base({ family: 'paper', badge: { kind: 'pen' }, line: { shape: 'marker', width: 2.6, taper: false, mode: 'branch', tip: 'none', shade: 0.28 }, bg: { color: '#c8a473', pattern: 'kraft', patternColor: 'rgba(90,60,30,.18)' }, box: { fill: 'solid', bgColor: 'branch', radius: 2, border: 0, shadow: 'paper', fit: false }, text: { font: 'nunito', size: 15, weight: 800, color: '#2b2521', muted: 'rgba(43,37,33,.7)', font1: 'grotesk', size1: 16, weight1: 700 }, root: { bg: '#f9c847', fg: '#2b2521', radius: 3, font: 'grotesk', size: 24, weight: 700, shape: 'box' }, palette: ['#4ab6d9', '#eb6092', '#abcc51', '#f39a4f', '#73cac4', '#f69dbb'] }) },
  manga: { label: 'Mangá / HQ', tribe: 'Anime e quadrinhos', ...base({ family: 'comic', badge: { kind: 'stamp' }, bg: { color: '#ffffff', pattern: 'halftone', patternColor: 'rgba(0,0,0,.18)' }, line: { color: '#000', shape: 'straight', width: 2.5, taper: false }, box: { fill: 'balloon', bgColor: '#fff', radius: 22, border: 2.5, borderColor: '#000', shadow: 'none' }, text: { font: 'bangers', size: 18, weight: 400, caps: true, color: '#000', muted: '#555' }, root: { bg: '#000', fg: '#fff', radius: 30, font: 'bangers', size: 28, weight: 400, shape: 'pill' } }) },
  selva: { label: 'Selva', tribe: 'Bem-estar, ecologia', ...base({ family: 'clean', badge: { kind: 'pill' }, bg: { color: '#eef0e6', pattern: 'none' }, line: { mode: 'branch', shape: 's', width: 3, taper: true }, box: { fill: 'solid', bgColor: '#ffffff', radius: 16, border: 1.5, borderColor: 'branch', shadow: 'none' }, text: { font: 'work', size: 14, color: '#22301f', muted: '#6b7a64' }, root: { bg: '#2f4a2b', fg: '#f0f4e8', radius: 40, font: 'work', weight: 600, shape: 'pill' }, palette: PAL_JUNGLE }) },
  slide: { label: 'Slide escuro', tribe: 'Palestras e projetor', ...base({ family: 'clean', badge: { kind: 'pill' }, bg: { color: '#1c1c21', pattern: 'none' }, line: { color: 'rgba(255, 255, 255, .4)', shape: 'round', width: 2, taper: false }, box: { fill: 'solid', bgColor: '#2a2a31', radius: 12, border: 0, shadow: 'none' }, text: { font: 'geist', size: 16, weight: 500, color: '#fafafa', muted: 'rgba(250,250,250,.55)' }, root: { bg: '#fafafa', fg: '#18181b', radius: 16, size: 22, weight: 700 }, ui: { sel: '#fff', dark: true } }) },
};
const STYLE_ORDER = ['grafite', 'corporativo', 'editorial', 'blueprint', 'tinta', 'pena', 'rabisco', 'sketchnote', 'caderno', 'lousa', 'brutalista', 'neon', 'terminal', 'pastel', 'aquarela', 'recorte', 'manga', 'selva', 'slide', 'colorido'];

const merge = (a, b) => { const o = { ...a }; for (const k in b) { if (b[k] && typeof b[k] === 'object' && !Array.isArray(b[k])) o[k] = { ...(a[k] || {}), ...b[k] }; else if (b[k] !== undefined) o[k] = b[k]; } return o; };
// resolve estilo do mapa (string ou {base, ...overrides}); aceita também o antigo m.theme
function resolveStyle(m) {
  let t = m && m.visual; if (!t && m && m.theme && typeof m.theme === 'string') t = { grafite: 'grafite', papel: 'tinta', oceano: 'blueprint', noite: 'slide' }[m.theme] || 'grafite';
  if (!t) return STYLES.grafite;
  if (typeof t === 'string') return STYLES[t === 'manuscrito' ? 'pena' : t] || STYLES.grafite;
  const b = STYLES[t.base === 'manuscrito' ? 'pena' : t.base] || STYLES.grafite; const { base: _b, ...rest } = t; return merge(b, rest);
}
const fontCss = (id) => (FONTS[id] ? FONTS[id].css : id ? `'${id}', system-ui, sans-serif` : FONTS.geist.css);
const branchColor = (S, i) => S.palette[((i % S.palette.length) + S.palette.length) % S.palette.length];

function bgStyle(S) {
  const b = S.bg; const c = b.patternColor;
  switch (b.pattern) {
    case 'dots': return { backgroundColor: b.color, backgroundImage: `radial-gradient(${c} 1px, transparent 1px)`, size: 22 };
    case 'squared': return { backgroundColor: b.color, backgroundImage: `linear-gradient(${c} 1px, transparent 1px), linear-gradient(90deg, ${c} 1px, transparent 1px)`, size: 19 };
    case 'grid': return { backgroundColor: b.color, backgroundImage: `linear-gradient(${c} 1px, transparent 1px), linear-gradient(90deg, ${c} 1px, transparent 1px)`, size: 40 };
    case 'blueprint': return { backgroundColor: b.color, backgroundImage: `linear-gradient(${c} 1px, transparent 1px), linear-gradient(90deg, ${c} 1px, transparent 1px), linear-gradient(rgba(255,255,255,.05) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.05) 1px, transparent 1px)`, size: 100, sizes: '100px 100px, 100px 100px, 20px 20px, 20px 20px' };
    case 'ruled': return { backgroundColor: b.color, backgroundImage: `linear-gradient(${c} 1.2px, transparent 1.2px)`, size: 30 };
    case 'lines': return { backgroundColor: b.color, backgroundImage: `linear-gradient(${c} 1px, transparent 1px)`, size: 32 };
    case 'paper': return { backgroundColor: b.color, backgroundImage: `radial-gradient(${c} 0.6px, transparent 0.8px), radial-gradient(${c} 0.5px, transparent 0.7px)`, size: 7, sizes: '7px 7px, 11px 11px', fixed: true };
    case 'noise': return { backgroundColor: b.color, backgroundImage: `radial-gradient(${c} 0.7px, transparent 0.9px), radial-gradient(rgba(0,0,0,.12) 0.6px, transparent 0.8px)`, size: 5, sizes: '5px 5px, 9px 9px', fixed: true };
    case 'kraft': return { backgroundColor: b.color, backgroundImage: `radial-gradient(${c} 0.7px, transparent 0.9px), radial-gradient(rgba(255,240,210,.25) 0.6px, transparent 0.8px), repeating-linear-gradient(115deg, transparent 0 11px, rgba(255,255,255,.035) 11px 12px)`, size: 6, sizes: '6px 6px, 13px 13px, 40px 40px', fixed: true };
    case 'halftone': return { backgroundColor: b.color, backgroundImage: `radial-gradient(${c} 1.4px, transparent 1.6px)`, size: 8, fixed: true };
    default: return { backgroundColor: b.color, backgroundImage: 'none', size: 0 };
  }
}

// estilo da caixa de um nó
function nodeBox(S, node, ctx) {
  const { depth, branch } = ctx; const t = node.type; const isRoot = t === 'root';
  const bc = branchColor(S, branch || 0);
  const lvl1 = !isRoot && depth === 1 && S.text.font1;
  const font = fontCss(isRoot ? S.root.font || S.text.font : lvl1 ? S.text.font1 : S.text.font);
  const pick = (v) => (v === 'branch' ? bc : v);
  const o = { fontFamily: font, textTransform: S.text.caps ? 'uppercase' : 'none', letterSpacing: S.text.caps ? '0.03em' : 'normal' };
  if (isRoot) {
    const sh = S.root.shape;
    Object.assign(o, { background: node.color || S.root.bg, color: S.root.fg, fontSize: S.root.size, lineHeight: 1.3, fontWeight: S.root.weight, padding: sh === 'none' ? '10px 6px' : '18px 24px', borderRadius: sh === 'pill' ? 999 : sh === 'circle' ? '50%' : S.root.radius, border: sh === 'none' ? 'none' : `1px solid ${node.color || S.root.bg}` });
    if (sh === 'oval') { o.borderRadius = '50% / 60%'; o.padding = '22px 44px'; o.minWidth = 230; o.maxWidth = 320; o.lineHeight = 1.05; o.sketchFill = S.root.bg; o.border = '2px solid #2a2a2a'; o.boxShadow = 'none'; o.minWidth = 170; o.textAlign = 'center'; o.letterSpacing = '0.04em'; o.handMeta = true; }
    if (sh === 'circle') { o.background = 'transparent'; o.border = 'none'; o.borderRadius = 999; o.padding = '34px 30px'; o.doodleRoot = S.ui.sel || '#e8552e'; o.boxShadow = 'none'; o.handMeta = true; o.minWidth = 150; o.lineHeight = 1.25; }
    if (sh === 'none' && node.color) { Object.assign(o, { background: node.color, border: 'none', borderRadius: 14, padding: '16px 26px', boxShadow: '0 8px 24px rgba(0,0,0,.14)', borderBottom: undefined }); o.color = readableText(node.color, S.root.fg, S.ui.dark); }
    else if (sh === 'none') { o.background = 'transparent'; o.border = 'none'; o.borderRadius = 0; o.padding = '8px 10px 12px';
      if (S.family === 'paint') { o.backgroundImage = `radial-gradient(ellipse 60% 100% at 50% 100%, color-mix(in oklch, ${S.palette[0]} 70%, white) 0%, color-mix(in oklch, ${S.palette[0]} 40%, white) 60%, transparent 100%)`; o.backgroundSize = '100% 14px'; o.backgroundRepeat = 'no-repeat'; o.backgroundPosition = 'bottom'; }
      else if (S.family === 'chalk' || S.family === 'notebook') { o.borderBottom = `3px solid ${S.root.fg}`; o.borderRadius = '0 0 255px 15px / 0 0 15px 225px'; }
      else if (S.family === 'quill') { o.borderBottom = `3px double ${S.root.fg}`; o.paddingBottom = 6; o.letterSpacing = '0.01em'; }
      else if (S.family === 'ballpoint') { o.borderBottom = 'none'; o.backgroundImage = wavySvg(S.root.fg, 3, 2); o.backgroundRepeat = 'repeat-x'; o.backgroundPosition = 'left bottom'; o.backgroundSize = '28px 6px'; o.paddingBottom = 14; }
      else o.borderBottom = `3px solid ${S.root.fg}`; }
    if (S.box.shadow === 'hard') o.boxShadow = `6px 6px 0 ${S.box.borderColor}`; else if (S.box.shadow === 'glow') o.boxShadow = `0 0 24px ${bc}`; else o.boxShadow = sh === 'none' || sh === 'circle' || sh === 'oval' ? 'none' : '0 8px 24px rgba(0,0,0,.18)';
    if (S.family === 'paper') { o.boxShadow = 'none'; o.filter = 'drop-shadow(3px 4px 0 rgba(60,40,20,.35))'; o.rotate = '-0.8deg'; o.borderRadius = 2; o.paperRoot = true; o.textTransform = 'uppercase'; o.letterSpacing = '0.04em'; o.lineHeight = 1.15; o.padding = '26px 26px 22px'; o.clipPath = 'polygon(0 2%, 2% 0, 30% 1%, 52% 0, 75% 1.2%, 98% 0, 100% 3%, 99% 40%, 100% 70%, 99.2% 97%, 97% 100%, 60% 99%, 40% 100%, 3% 99%, 0 96%, 0.8% 60%, 0 30%)'; o.tapeCorners = true; }
    return o;
  }
  const b = S.box; const fill = b.fill;
  const small = t === 'substep'; const fs = small ? Math.max(11, S.text.size - 1.5) : S.text.size;
  Object.assign(o, { color: S.text.color, fontSize: lvl1 && S.text.size1 ? S.text.size1 : fs, lineHeight: 1.45, fontWeight: lvl1 && S.text.weight1 ? S.text.weight1 : S.text.weight, padding: small ? '7px 11px' : '10px 14px', borderRadius: b.radius });
  let bg = pick(b.bgColor), bd = pick(b.borderColor), bw = b.border;
  if (S.types.on && !node.color) {
    if (t === 'step') { bg = S.types.step; bd = S.types.stepBd; }
    else if (t === 'example') { bg = S.types.example; bd = S.types.exampleBd; }
    else if (t === 'proof') { bg = S.types.proof; bd = S.types.proofBd; }
    else if (t === 'substep') { bg = S.types.substep; bd = 'transparent'; bw = Math.min(bw, 1); }
    else if (t === 'concept' || (t === 'note' && depth === 1)) { bd = bc; bw = Math.max(bw, 2); }
  }
  if (node.color) { bd = node.color; bg = fill === 'solid' && b.bgColor === 'branch' ? node.color : `color-mix(in oklch, ${node.color} 14%, ${fill === 'none' || fill === 'underline' ? 'transparent' : pick(b.bgColor)})`; bw = Math.max(bw, 1.5); }
  const special = (t === 'example' || t === 'proof') && !node.color;
  if (special && !S.types.on && typeof bg === 'string' && !/transparent|gradient/.test(bg)) bg = `color-mix(in oklch, ${S.text.color} 7%, ${bg})`;
  const bs = b.borderStyle === 'hand' ? 'solid' : b.borderStyle;
  switch (fill) {
    case 'none': Object.assign(o, { background: 'transparent', border: 'none', padding: small ? '5px 10px' : '6px 12px', lineHeight: 1.4 }); break;
    case 'underline': Object.assign(o, { background: 'transparent', border: 'none', borderBottom: `${Math.max(1, bw || 1)}px solid ${bd === 'transparent' ? S.text.color : node.color || (S.line.mode === 'branch' ? bc : S.text.color)}`, borderRadius: 0, padding: small ? '5px 10px 5px' : '6px 12px 6px', lineHeight: 1.4 }); break;
    case 'highlight': Object.assign(o, { background: `linear-gradient(transparent 22%, ${node.color ? `color-mix(in oklch, ${node.color} 40%, #fff)` : bc} 22%, ${node.color ? `color-mix(in oklch, ${node.color} 40%, #fff)` : bc} 88%, transparent 88%)`, border: 'none', borderRadius: 2, padding: small ? '2px 6px' : '3px 8px' }); break;
    case 'outline': Object.assign(o, { background: bg, border: `${bw}px ${bs} ${bd}` }); break;
    case 'sketch': { const c = node.color || bc; const lvl = ctx.depth === 1;
      if (lvl) Object.assign(o, { background: c, sketchFill: c, border: 'none', borderRadius: 3, padding: small ? '10px 20px' : '12px 24px', roughBox: '#2a2a2a', cornerBracket: 'both', lineHeight: 1.15, textAlign: 'center' });
      else Object.assign(o, { background: 'transparent', border: 'none', borderRadius: 0, padding: '4px 6px 4px 18px', lineHeight: 1.2, sketchMark: node.type === 'proof' ? 'star' : node.type === 'substep' ? 'dash' : 'dot', textAlign: 'left', highlight: node.type === 'example' ? null : (hashId(node.id) >>> 7) % 3 === 0 ? c : null });
      break; }
    case 'doodle': { const c = node.color || bc; const shp = node.type === 'example' ? 'oval' : node.type === 'proof' ? 'pill' : node.type === 'step' ? 'round' : (hashId(node.id) >>> 5) % 3 === 0 ? 'oval' : (hashId(node.id) >>> 5) % 3 === 1 ? 'pill' : 'round';
      Object.assign(o, { background: 'transparent', border: 'none', borderRadius: 14, padding: shp === 'oval' ? (small ? '10px 22px' : '12px 26px') : shp === 'pill' ? (small ? '7px 18px' : '9px 20px') : (small ? '8px 16px' : '10px 18px'), lineHeight: 1.35, doodle: c, doodleShape: shp, fontStyle: 'normal', textAlign: shp === 'oval' ? 'center' : undefined }); break; }
    case 'wavy': { const c = node.color || (S.line.mode === 'branch' ? bc : S.text.color); const hh = hashId(node.id); Object.assign(o, { background: 'transparent', border: 'none', borderRadius: 0, backgroundImage: wavySvg(c, 1.6, hh % 3), backgroundRepeat: 'repeat-x', backgroundPosition: `${-(hh % 11)}px 100%`, backgroundSize: '22px 5px', padding: small ? '5px 8px 8px' : '6px 10px 9px', lineHeight: 1.4 }); break; }
    case 'watercolor': { const hh = hashId(node.id); const r4 = [40 + (hh % 20), 45 + ((hh >> 3) % 20), 42 + ((hh >> 6) % 22), 46 + ((hh >> 9) % 18)]; const r5 = [55 - ((hh >> 2) % 18), 48 + ((hh >> 5) % 16), 52 - ((hh >> 8) % 14), 44 + ((hh >> 11) % 20)];
      Object.assign(o, { background: `radial-gradient(ellipse at ${30 + (hh % 30)}% ${35 + ((hh >> 4) % 30)}%, color-mix(in oklch, ${bc} 55%, white) 0%, ${bc} 62%, color-mix(in oklch, ${bc} 85%, #6b5a4a) 96%, transparent 100%)`, border: 'none', borderRadius: `${r4.join('% ')}% / ${r5.join('% ')}%`, padding: small ? '9px 16px' : '13px 22px', boxShadow: 'none' }); break; }
    case 'balloon': Object.assign(o, { background: bg, border: `${bw}px ${bs} ${bd}`, borderRadius: b.radius }); break;
    default: Object.assign(o, { background: bg, border: bw ? `${bw}px ${bs} ${bd}` : 'none' });
  }
  if (fill === 'solid' && b.bgColor === 'branch' && !node.color) { o.color = S.text.color; }
  // contraste automático: fundo escuro pede letra clara, fundo claro pede letra escura
  { const bgc = String(o.background || ''); const flat = /^(#[0-9a-f]{6}|oklch\([^)]*\))$/i.test(bgc) ? bgc : null;
    if (flat && (fill === 'solid' || fill === 'balloon' || fill === 'watercolor')) o.color = readableText(flat, o.color, S.ui.dark);
    else if (!flat && node.color && (fill === 'solid' || fill === 'balloon')) { /* color-mix 14%: fundo segue o do estilo */ o.color = readableText(S.bg.color, o.color, S.ui.dark); }
    else if (fill === 'outline' || fill === 'none' || fill === 'underline') { const under = flat && !/transparent/.test(bgc) ? flat : S.bg.color; o.color = readableText(under, o.color, S.ui.dark); }
  }
  if (fill !== 'watercolor') switch (b.shadow) {
    case 'hard': o.boxShadow = `4px 4px 0 ${bd === 'transparent' ? '#000' : bd}`; break;
    case 'glow': o.boxShadow = `0 0 14px ${bd}, inset 0 0 8px color-mix(in oklch, ${bd} 30%, transparent)`; break;
    case 'paper': o.boxShadow = 'none'; o.filter = 'drop-shadow(3px 4px 0 rgba(60,40,20,.28)) drop-shadow(0 8px 10px rgba(60,40,20,.18))'; break;
    case 'soft': o.boxShadow = fill === 'none' || fill === 'underline' || fill === 'highlight' ? 'none' : '0 1px 2px rgba(0,0,0,.06)'; break;
    default: o.boxShadow = 'none';
  }
  if (S.family === 'paper') {
    o.filter = 'drop-shadow(2px 3px 0 rgba(60,40,20,.35))';
    const hh = hashId(node.id); const rot = (((hh >>> 4) % 7) - 3) * 0.6; const j = (k) => 1 + ((hh >> k) & 3) * 0.9;
    o.tape = true;
    const pc = String(o.background || ''); const mm = pc.match(/^#([0-9a-f]{6})$/i);
    let lum = 1; if (mm) { const n = parseInt(mm[1], 16); const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }); lum = 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]; }
    const cWhite = 1.05 / (lum + 0.05), cDark = (lum + 0.05) / (0.0206 + 0.05); o.color = cWhite > cDark ? '#ffffff' : '#2b2521';
    o.borderRadius = 2; o.rotate = `${rot}deg`; o.padding = small ? '9px 13px' : '12px 16px';
    const kind = (hh >>> 7) % 4;
    if (kind === 0) o.clipPath = `polygon(${j(0) * 2}% 0, 100% ${j(2)}%, ${100 - j(4) * 2}% 100%, 0 ${100 - j(6)}%)`; // trapézio torto
    else if (kind === 1) o.clipPath = `polygon(0 ${8 + j(0)}%, ${6 + j(2)}% 0, 100% ${j(4)}%, 100% ${88 - j(6)}%, ${94 - j(8)}% 100%, 0 100%)`; // cantos cortados
    else if (kind === 2) o.clipPath = `polygon(0 0, ${92 - j(0)}% ${j(2)}%, 100% ${12 + j(4)}%, 100% 100%, ${j(6) * 2}% ${100 - j(8)}%, 0 ${100 - j(10) * 3}%)`; // etiqueta com ponta
    else o.clipPath = `polygon(0 ${j(0)}%, ${25 + j(2)}% 0, ${50 + j(4)}% ${j(6)}%, ${75 - j(8)}% 0, 100% ${j(10)}%, 100% ${100 - j(12)}%, ${75 + j(14)}% 100%, ${50 - j(16)}% ${100 - j(18)}%, ${25 - j(20)}% 100%, 0 ${100 - j(22)}%)`; // recorte ondulado
    o.backgroundImage = 'radial-gradient(rgba(0,0,0,.05) 0.6px, transparent 0.8px), repeating-linear-gradient(0deg, transparent 0 3px, rgba(255,255,255,.05) 3px 4px)'; o.backgroundSize = '5px 5px, 100% 4px';
    o.padding = small ? '12px 16px 10px' : '16px 20px 12px';
  }
  if (special) {
    const branchBoxed = S.box.bgColor === 'branch' || S.box.borderColor === 'branch' || S.box.fill === 'watercolor' || S.box.fill === 'highlight';
    const ink = node.color || (S.types.on ? (t === 'example' ? S.types.exampleBd : S.types.proofBd) : (S.line.mode === 'branch' || branchBoxed ? bc : S.text.color));
    const fam = S.family; const hh = hashId(node.id); const ex = t === 'example';
    const clear = () => { o.border = undefined; o.borderBottom = undefined; o.borderLeft = undefined; o.borderTop = undefined; o.borderRight = undefined; o.boxShadow = 'none'; };
    if (fam === 'paint') {
      // exemplo: respingo mais claro e aguado, sem contorno; prova: mancha densa com "borda de pigmento" e tinta mais escura
      clear(); const r4 = [50 + (hh % 20), 40 + ((hh >> 3) % 25), 55 - ((hh >> 6) % 20), 45 + ((hh >> 9) % 20)];
      o.borderRadius = `${r4.join('% ')}% / ${r4.slice().reverse().join('% ')}%`;
      if (ex) { o.background = `radial-gradient(ellipse at 40% 45%, color-mix(in oklch, ${ink} 25%, white) 0%, color-mix(in oklch, ${ink} 45%, white) 70%, transparent 100%)`; o.fontStyle = 'italic'; o.padding = small ? '10px 18px' : '14px 24px'; }
      else { o.background = ink; o.color = S.text.color; o.fontWeight = 600; o.fontVariant = 'small-caps'; o.letterSpacing = '0.03em'; o.padding = small ? '10px 18px' : '14px 24px'; o.boxShadow = `inset 0 0 0 3px color-mix(in oklch, ${ink} 55%, black), inset 0 0 14px 4px color-mix(in oklch, ${ink} 75%, black)`; }
    } else if (fam === 'chalk') {
      clear(); o.background = 'transparent';
      if (ex) { o.border = `1.5px dashed color-mix(in oklch, ${S.text.color} 60%, transparent)`; o.borderRadius = '255px 15px 225px 15px / 15px 225px 15px 255px'; o.fontStyle = 'italic'; o.padding = small ? '8px 14px' : '10px 16px'; }
      else { o.background = `color-mix(in oklch, ${S.text.color} 14%, transparent)`; o.borderRadius = 4; o.boxShadow = `inset 0 0 0 2px color-mix(in oklch, ${S.text.color} 70%, transparent)`; o.textDecoration = 'underline'; o.textDecorationStyle = 'wavy'; o.textUnderlineOffset = '4px'; o.padding = small ? '8px 14px' : '10px 16px'; }
    } else if (fam === 'terminal') {
      clear(); o.borderRadius = 0; o.background = S.box.bgColor === 'branch' ? 'transparent' : pick(S.box.bgColor);
      if (ex) { o.border = `1px dotted ${ink}`; o.color = `color-mix(in oklch, ${S.text.color} 75%, ${S.bg.color})`; o.fontStyle = 'italic'; }
      else { o.background = ink; o.color = S.bg.color; o.fontWeight = 700; o.border = `1px solid ${ink}`; }
    } else if (fam === 'comic') {
      clear(); o.border = `${S.box.border || 2.5}px solid ${S.box.borderColor === 'branch' ? bc : S.box.borderColor}`;
      if (ex) { o.borderRadius = '50% / 60%'; o.background = '#fff'; o.fontStyle = 'italic'; o.padding = small ? '10px 22px' : '14px 28px'; o.borderStyle = 'dashed'; }
      else { o.borderRadius = 0; o.background = '#ffe94a'; o.color = '#000'; o.borderRadius = '2px 14px 2px 14px'; o.boxShadow = '4px 4px 0 #000'; o.fontWeight = 700; }
    } else if (fam === 'brutal') {
      clear(); o.border = `3px solid #000`; o.borderRadius = 0;
      if (ex) { o.background = 'repeating-linear-gradient(45deg, #fff 0 6px, #f0f0f0 6px 12px)'; o.fontStyle = 'italic'; o.boxShadow = 'none'; }
      else { o.background = '#000'; o.color = '#fff'; o.boxShadow = `6px 6px 0 ${S.palette[0]}`; }
    } else if (fam === 'paper') {
      clear(); const hh2 = hashId(node.id); o.backgroundImage = 'none';
      if (ex) { o.background = '#fff9b1'; o.color = '#3b2f1e'; o.borderRadius = 1; o.clipPath = 'none'; o.rotate = `${(((hh2 >>> 3) % 9) - 4) * 0.8}deg`; o.fontStyle = 'italic'; o.fontWeight = 600; o.padding = small ? '14px 16px 14px' : '18px 18px 18px'; o.borderTop = '14px solid rgba(0,0,0,.06)'; o.filter = 'drop-shadow(2px 4px 3px rgba(60,40,20,.3))'; o.tape = false; }
      else { o.background = '#fbf8f1'; o.color = '#2b2521'; o.borderRadius = 1; o.clipPath = 'none'; o.rotate = `${(((hh2 >>> 5) % 5) - 2) * 0.7}deg`; o.border = 'none'; o.backgroundImage = 'repeating-linear-gradient(0deg, transparent 0 21px, rgba(60,90,160,.18) 21px 22px)'; o.backgroundSize = '100% 22px'; o.fontWeight = 700; o.padding = small ? '14px 18px 12px' : '16px 22px 14px 20px'; o.filter = 'drop-shadow(2px 3px 0 rgba(60,40,20,.35))'; o.stamp = true; o.tape = true; }
    } else if (fam === 'neon') {
      clear(); o.borderRadius = S.box.radius;
      if (ex) { o.border = `1px dashed ${ink}`; o.background = 'transparent'; o.color = `color-mix(in oklch, ${ink} 70%, white)`; o.fontStyle = 'italic'; o.boxShadow = 'none'; }
      else { o.border = `2px solid ${ink}`; o.background = `color-mix(in oklch, ${ink} 18%, transparent)`; o.boxShadow = `0 0 18px ${ink}, inset 0 0 12px color-mix(in oklch, ${ink} 40%, transparent)`; o.fontWeight = 700; o.textShadow = `0 0 8px ${ink}`; }
    } else if (fam === 'notebook') {
      clear(); o.background = 'transparent';
      if (ex) { o.background = `linear-gradient(transparent 22%, color-mix(in oklch, ${ink} 60%, #fff) 22%, color-mix(in oklch, ${ink} 60%, #fff) 88%, transparent 88%)`; o.borderRadius = 2; o.fontStyle = 'italic'; o.padding = small ? '2px 8px' : '3px 10px'; }
      else { o.border = `2px solid ${S.text.color}`; o.borderRadius = '255px 15px 225px 15px / 15px 225px 15px 255px'; o.background = 'rgba(255,255,255,.6)'; o.fontWeight = 700; o.padding = small ? '6px 12px' : '8px 14px'; }
    } else if (fam === 'sketch') {
      if (ex) { o.background = '#f4a48f'; o.sketchFill = '#f4a48f'; o.border = '2px solid #2a2a2a'; o.borderRadius = '50% / 55%'; o.padding = small ? '10px 26px' : '12px 30px'; o.minWidth = 180; o.speechTail = true; o.lineHeight = 1.1; o.sketchMark = null; o.highlight = null; o.fontStyle = 'normal'; o.textAlign = 'center'; }
      else { o.fontWeight = 700; }
    } else if (fam === 'doodle') {
      if (ex) { o.doodle = '#b7c934'; o.fontStyle = 'italic'; o.doodleIcon = 'bulb'; }
      else { o.doodleStrong = true; o.doodleIcon = 'check'; }
    } else if (fam === 'quill') {
      clear(); o.background = 'transparent'; o.borderRadius = 0;
      if (ex) { o.borderLeft = `1px solid ${S.text.color}`; o.color = `color-mix(in oklch, ${S.text.color} 85%, ${S.bg.color})`; o.padding = small ? '2px 8px 2px 12px' : '3px 10px 3px 14px'; o.fontSize = (o.fontSize || 15) * 0.95; }
      else { o.background = 'transparent'; o.padding = small ? '4px 30px 4px 8px' : '6px 34px 6px 10px'; o.waxSeal = S.palette[1] || '#7a1f1f'; }
    } else if (fam === 'ballpoint') {
      clear(); o.background = 'transparent'; o.borderRadius = 0; o.backgroundImage = 'none';
      if (ex) { o.borderLeft = `2px solid ${ink}`; o.borderTop = `2px solid ${ink}`; o.borderBottom = `2px solid ${ink}`; o.borderRadius = '6px 0 0 6px / 12px 0 0 12px'; o.borderRight = 'none'; o.padding = small ? '4px 8px 4px 10px' : '5px 10px 5px 12px'; o.fontStyle = 'italic'; }
      else { o.border = `1.8px solid ${ink}`; o.borderRadius = '255px 25px 225px 25px / 25px 225px 25px 255px'; o.rotate = '-0.6deg'; o.padding = small ? '6px 12px' : '8px 14px'; }
    } else if (fam === 'ink') {
      clear(); o.background = 'transparent'; o.borderRadius = 0;
      if (ex) { o.borderLeft = `2px solid color-mix(in oklch, ${S.text.color} 45%, transparent)`; o.fontStyle = 'italic'; o.color = `color-mix(in oklch, ${S.text.color} 80%, ${S.bg.color})`; o.padding = small ? '4px 10px 4px 12px' : '6px 12px 6px 14px'; }
      else { o.borderTop = `1px solid ${S.text.color}`; o.borderBottom = `3px double ${S.text.color}`; o.fontVariant = 'small-caps'; o.letterSpacing = '0.02em'; o.padding = small ? '6px 10px' : '8px 12px'; }
    } else {
      // clean: nota com canto dobrado e tracejado; prova: bloco com faixa lateral
      const r = typeof o.borderRadius === 'number' ? o.borderRadius : 10;
      if (ex) { o.borderRadius = `2px ${Math.max(r, 12)}px ${Math.max(r, 12)}px ${Math.max(r, 12)}px`; o.background = fill === 'none' || fill === 'underline' ? `color-mix(in oklch, ${ink} 10%, transparent)` : `color-mix(in oklch, ${ink} 12%, ${S.bg.color})`; o.border = `1.5px dashed ${ink}`; o.borderBottom = undefined; o.fontStyle = 'italic'; o.boxShadow = 'none'; o.padding = small ? '8px 12px' : '10px 14px'; }
      else { o.borderRadius = 3; o.borderLeft = `5px solid ${ink}`; o.borderTop = o.borderRight = o.borderBottom = `1px solid color-mix(in oklch, ${ink} 40%, transparent)`; o.border = undefined; o.background = fill === 'none' || fill === 'underline' ? `color-mix(in oklch, ${ink} 7%, transparent)` : `color-mix(in oklch, ${ink} 6%, ${S.bg.color})`; o.fontWeight = Math.max(500, +o.fontWeight || 400); o.boxShadow = 'none'; o.padding = small ? '8px 12px' : '10px 14px'; }
    }
  }
  for (const k in o) if (o[k] === undefined) delete o[k];
  return o;
}
function hashId(s) { let h = 0; for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0; return h; }

// paleta de amostras coerente com o estilo ativo (usada nos seletores de cor do nó)
function okl(c){ const m=/oklch\(([\d.]+) ([\d.]+) ([\d.]+)\)/.exec(c); if(m) return {l:+m[1],c:+m[2],h:+m[3]}; const x=/^#([0-9a-f]{6})$/i.exec(c||''); if(!x) return null; const n=parseInt(x[1],16); let r=(n>>16&255)/255,g=(n>>8&255)/255,b=(n&255)/255; const lin=(v)=>v<=0.04045?v/12.92:Math.pow((v+0.055)/1.055,2.4); r=lin(r);g=lin(g);b=lin(b); const l_=Math.cbrt(0.4122214708*r+0.5363325363*g+0.0514459929*b),m_=Math.cbrt(0.2119034982*r+0.6806995451*g+0.1073969566*b),s_=Math.cbrt(0.0883024619*r+0.2817188376*g+0.6299787005*b); const L=0.2104542553*l_+0.7936177850*m_-0.0040720468*s_,A=1.9779984951*l_-2.4285922050*m_+0.4505937099*s_,B=0.0259040371*l_+0.7827717662*m_-0.8086757660*s_; let h=Math.atan2(B,A)*180/Math.PI; if(h<0)h+=360; return {l:L,c:Math.hypot(A,B),h}; }
const oks=(o)=>`oklch(${o.l.toFixed(3)} ${o.c.toFixed(3)} ${o.h.toFixed(1)})`;
function lumOf(c) { const o = okl(c); if (!o) return null; // aproximação: L de oklch -> luminância relativa
  const Y = Math.pow(o.l, 3); return Math.max(0, Math.min(1, Y)); }
function contrast(l1, l2) { const [a, b] = l1 > l2 ? [l1, l2] : [l2, l1]; return (a + 0.05) / (b + 0.05); }
// devolve a cor de texto legível sobre bg; se `wanted` já lê bem, mantém
function readableText(bg, wanted, dark) {
  const lb = lumOf(bg); if (lb == null) return wanted;
  if (wanted) { const lw = lumOf(wanted); if (lw != null && contrast(lb, lw) >= 3) return wanted; }
  return contrast(lb, 1) >= contrast(lb, 0.02) ? '#ffffff' : '#1a1a1e';
}
function wavySvg(color, w, seed) { const a = 1.6 + (seed % 3) * 0.3; const d = `M0 3 Q 5.5 ${3 - a} 11 3 T 22 3`; const s = `<svg xmlns='http://www.w3.org/2000/svg' width='22' height='6' viewBox='0 0 22 6'><path d='${d}' fill='none' stroke='${color}' stroke-width='${w}' stroke-linecap='round'/></svg>`; return `url("data:image/svg+xml,${encodeURIComponent(s)}")`; }
function stylePalette(S) {
  const pal = (S.palette || PAL_VIVID).slice(0, 6).map(okl).filter(Boolean);
  const dark = !!S.ui.dark; const fam = S.family;
  // segunda linha: variação no mesmo "clima" do estilo
  const shift = (o) => {
    if (fam === 'neon') return { l: Math.min(0.95, o.l + 0.06), c: Math.max(0.12, o.c * 0.7), h: (o.h + 20) % 360 };
    if (fam === 'paint' || fam === 'notebook') return { l: Math.min(0.94, o.l + 0.05), c: o.c * 0.7, h: (o.h + 25) % 360 };
    if (o.l > 0.75) return { l: o.l - 0.06, c: Math.min(0.13, o.c * 1.3), h: (o.h + 18) % 360 }; // pastéis: um tom mais cheio
    return { l: Math.min(0.9, o.l + 0.18), c: o.c * 0.75, h: (o.h + 15) % 360 }; // vivas: um tom mais claro
  };
  const box = pal.map(oks).concat(pal.map((o) => oks(shift(o))));
  const bgL = (okl(S.bg.color) || { l: dark ? 0.2 : 0.97 }).l;
  const neutrals = dark ? ['#ffffff', '#d4d4d8', '#a1a1aa', '#52525b'] : ['#18181b', '#52525b', '#a1a1aa', '#ffffff'];
  const ink = pal.map((o) => oks({ l: dark ? Math.max(o.l, 0.78) : Math.min(o.l, 0.5), c: Math.max(o.c, 0.1), h: o.h }));
  const line = pal.map((o) => oks({ l: dark ? Math.max(o.l, 0.7) : bgL > 0.9 && o.l > 0.75 ? o.l - 0.12 : o.l, c: o.c, h: o.h }));
  return { box, text: neutrals.concat(ink), line: neutrals.slice(0, 3).concat(line) };
}

// cor da linha para um galho
function darken(hex, amt) { const m = /^#([0-9a-f]{6})$/i.exec(hex || ''); if (!m) return hex; const n = parseInt(m[1], 16); const f = 1 - amt; const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => Math.round(c * f)); return '#' + ch.map((c) => c.toString(16).padStart(2, '0')).join(''); }
function edgeStroke(S, branch, depth, nodeColor) {
  if (S.line.mode === 'node' && nodeColor) return nodeColor;
  if (S.line.mode === 'branch') { const c = branchColor(S, branch); return S.line.shade ? darken(c, S.line.shade) : c; }
  return S.line.color;
}
function edgeWidth(S, depth) { const w = S.line.width; return S.line.taper ? Math.max(1, w - (depth - 1) * 0.5) : w; }

// re-desenha o caminho conforme a forma (a partir do M x1 y1 C … x2 y2 padrão do layout)
function reshape(d, shape, seed) {
  const m = d.match(/M ([-\d.]+) ([-\d.]+) C ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)/);
  if (!m || shape === 'curve') return d;
  let [x1, y1, cx1, cy1, cx2, cy2, x2, y2] = m.slice(1).map(Number);
  // orientação vem do layout: tronco horizontal (cx1 == cx2) ou vertical (cy1 == cy2); só sem tronco usa dx/dy
  const hasHX = Math.abs(cx1 - cx2) < 0.5 && Math.abs(cx1 - x1) > 0.5, hasVY = Math.abs(cy1 - cy2) < 0.5 && Math.abs(cy1 - y1) > 0.5;
  const horiz0 = hasHX ? true : hasVY ? false : Math.abs(x2 - x1) > Math.abs(y2 - y1);
  const MX = hasHX ? cx1 : (x1 + x2) / 2;
  const MY = hasVY ? cy1 : (y1 + y2) / 2;
  if (shape === 'marker') {
    // rabisco leve: vai até o destino, volta parte do caminho e vai de novo, cada passada com tremida própria
    const h = hashId(seed || d); const len0 = Math.hypot(x2 - x1, y2 - y1) || 1; const ux = (x2 - x1) / len0, uy = (y2 - y1) / len0; const nx = -uy, ny = ux; const o = 14;
    const sx = x1 - ux * o, sy = y1 - uy * o, ex = x2 + ux * o, ey = y2 + uy * o; const dx = ex - sx, dy = ey - sy;
    const j = (k, s) => ((((h >>> k) & 7) - 3.5) * s);
    const seg = (ax, ay, bx, by, k, amp) => { const ddx = bx - ax, ddy = by - ay; const w1 = j(k, amp) + amp, w2 = j(k + 3, amp) - amp; return `C ${ax + ddx * 0.3 + nx * w1} ${ay + ddy * 0.3 + ny * w1} ${ax + ddx * 0.7 + nx * w2} ${ay + ddy * 0.7 + ny * w2} ${bx} ${by}`; };
    const passes = 2; const back = 0.28 + ((h >>> 13) & 3) * 0.05;
    let p = `M ${sx} ${sy} ` + seg(sx, sy, ex, ey, 0, 1.2);
    for (let i = 1; i < passes; i++) { const bx = ex - dx * back + nx * j(15 + i * 4, 1.2), by = ey - dy * back + ny * j(15 + i * 4, 1.2); p += ' ' + seg(ex, ey, bx, by, 6 + i * 5, 2.2) + ' ' + seg(bx, by, ex + nx * j(20 + i, 0.8), ey + ny * j(20 + i, 0.8), 9 + i * 5, 1.8); }
    return p;
  }
  // encaixe: se quase alinhado, desenha reto
  const SNAP = 8;
  if (Math.abs(y2 - y1) <= SNAP && Math.abs(x2 - x1) > 20) return `M ${x1} ${y1} L ${x2} ${y2}`;
  if (Math.abs(x2 - x1) <= SNAP && Math.abs(y2 - y1) > 20) return `M ${x1} ${y1} L ${x2} ${y2}`;
  if (shape === 'straight') return `M ${x1} ${y1} L ${x2} ${y2}`;
  if (shape === 'ortho') { return horiz0 ? `M ${x1} ${y1} L ${MX} ${y1} L ${MX} ${y2} L ${x2} ${y2}` : `M ${x1} ${y1} L ${x1} ${MY} L ${x2} ${MY} L ${x2} ${y2}`; }
  if (shape === 'quill') {
    // pena: traço único com pressão variável, firme no início e afinando no fim; devolve fita fechada (preenchimento)
    const h = hashId(seed || d); const j = (k) => (((h >> k) & 7) - 3.5) * 1.3; const N = 14; const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    const c1x = x1 + (x2 - x1) * 0.35 + j(0), c1y = y1 + j(2) - 4, c2x = x1 + (x2 - x1) * 0.65 + j(4), c2y = y2 + j(6) + 3;
    const B = (t) => { const u = 1 - t; return [u*u*u*x1 + 3*u*u*t*c1x + 3*u*t*t*c2x + t*t*t*x2, u*u*u*y1 + 3*u*u*t*c1y + 3*u*t*t*c2y + t*t*t*y2]; };
    const L = [], Rr = []; const w0 = 1.9;
    for (let i = 0; i <= N; i++) { const t = i / N; const [px, py] = B(t); const [qx, qy] = B(Math.min(1, t + 0.01)); const dx = qx - px, dy = qy - py; const ln = Math.hypot(dx, dy) || 1; const nx = -dy / ln, ny = dx / ln; const w = (w0 * (0.35 + 0.65 * Math.pow(1 - t, 1.4)) + 0.25) / 2 * (1 + 0.12 * Math.sin(t * 9 + (h % 7))); L.push(`${px + nx * w} ${py + ny * w}`); Rr.push(`${px - nx * w} ${py - ny * w}`); }
    return `M ${L.join(' L ')} L ${Rr.reverse().join(' L ')} Z`;
  }
  if (shape === 'petal') {
    // seta gorda que É a ligação: fita verde do nó pai até o filho, seguindo a curva do galho, cabeça barbada no filho
    const hh = hashId(seed || d); const jj = (k, s = 1) => ((((hh >>> k) & 7) - 3.5) * s);
    const dist = Math.hypot(x2 - x1, y2 - y1) || 1; const ux = (x2 - x1) / dist, uy = (y2 - y1) / dist;
    const gap = 8, headLen = 24, headHalf = 19;
    // ponta segue a tangente FINAL da curva (não a reta nó→nó), senão a cabeça entorta
    const sy = uy * 16, sx = -Math.abs(uy) * 6; // separa as bases ao longo da borda do nó
    const P0 = [x1 + sx, y1 + sy], P1 = [cx1 + sx * 0.5, cy1 + sy * 0.6], P2 = [cx2, cy2], P3 = [x2, y2];
    const cub = (t) => { const u = 1 - t; return [u*u*u*P0[0] + 3*u*u*t*P1[0] + 3*u*t*t*P2[0] + t*t*t*P3[0], u*u*u*P0[1] + 3*u*u*t*P1[1] + 3*u*t*t*P2[1] + t*t*t*P3[1]]; };
    const cubD = (t) => { const u = 1 - t; const dx = 3*u*u*(P1[0]-P0[0]) + 6*u*t*(P2[0]-P1[0]) + 3*t*t*(P3[0]-P2[0]); const dy = 3*u*u*(P1[1]-P0[1]) + 6*u*t*(P2[1]-P1[1]) + 3*t*t*(P3[1]-P2[1]); const l = Math.hypot(dx,dy)||1; return [dx/l, dy/l]; };
    const [edx, edy] = cubD(1); const tip = [x2 - edx * gap, y2 - edy * gap];
    // t do pescoço: recua headLen+gap a partir do fim
    const neckDist = gap + headLen; const tNeck = Math.max(0.05, 1 - neckDist / dist);
    const Nc = cub(tNeck); const [tanx, tany] = cubD(tNeck); const pnx = -tany, pny = tanx;
    const M = 12; const w = 14; const Lp = [], Rp = []; const tStart = Math.min(0.3, 30 / dist);
    for (let i = 0; i <= M; i++) { const t = tStart + (i / M) * (tNeck - tStart); const c = cub(t); const [tx, ty] = cubD(t); const px = -ty, py = tx; const taper = 1 - 0.5 * (i / M); Lp.push([c[0] + px * w * taper, c[1] + py * w * taper]); Rp.push([c[0] - px * w * taper, c[1] - py * w * taper]); }
    const barbL = [Nc[0] + pnx * headHalf, Nc[1] + pny * headHalf];
    const barbR = [Nc[0] - pnx * headHalf, Nc[1] - pny * headHalf];
    const outline = [...Lp, barbL, tip, barbR, ...Rp.reverse()];
    const rp = (P2a, r) => { const n = P2a.length; let s = ''; for (let i = 0; i < n; i++) { const p0 = P2a[(i - 1 + n) % n], p1 = P2a[i], p2 = P2a[(i + 1) % n]; const v1x = p0[0] - p1[0], v1y = p0[1] - p1[1], v2x = p2[0] - p1[0], v2y = p2[1] - p1[1]; const l1 = Math.hypot(v1x, v1y) || 1, l2 = Math.hypot(v2x, v2y) || 1; const rr = Math.min(r, l1 / 2, l2 / 2); const ax = (p1[0] + v1x / l1 * rr).toFixed(1), ay = (p1[1] + v1y / l1 * rr).toFixed(1); const bx2 = (p1[0] + v2x / l2 * rr).toFixed(1), by2 = (p1[1] + v2y / l2 * rr).toFixed(1); s += (i === 0 ? `M ${ax} ${ay} ` : `L ${ax} ${ay} `) + `Q ${p1[0].toFixed(1)} ${p1[1].toFixed(1)} ${bx2} ${by2} `; } return s + 'Z'; };
    return rp(outline, 5);
  }
  if (shape === 'fatarrow') {
    // seta gorda: fita afinando (base larga → pescoço fino) e cabeça, com TODOS os cantos arredondados
    const N = 12; const pts = []; const c1x = +m[3], c1y = +m[4], c2x = +m[5], c2y = +m[6];
    for (let i = 0; i <= N; i++) { const t = i / N, u = 1 - t; pts.push([u*u*u*x1 + 3*u*u*t*c1x + 3*u*t*t*c2x + t*t*t*x2, u*u*u*y1 + 3*u*u*t*c1y + 3*u*t*t*c2y + t*t*t*y2]); }
    const headLen = 22; const L = pts.length; const ex = pts[L-1][0], ey = pts[L-1][1]; const px = pts[L-2][0], py = pts[L-2][1]; let dx = ex - px, dy = ey - py; const dl = Math.hypot(dx, dy) || 1; dx /= dl; dy /= dl;
    const bx = ex - dx * headLen, by = ey - dy * headLen; const nx = -dy, ny = dx;
    const body = pts.slice(0, L - 1); body.push([bx, by]);
    const Lf = [], Rr = []; for (let i = 0; i < body.length; i++) { const x = body[i][0], y = body[i][1]; const nxt = body[Math.min(i + 1, body.length - 1)], prv = body[Math.max(i - 1, 0)]; let tx = nxt[0] - prv[0], ty = nxt[1] - prv[1]; const tl = Math.hypot(tx, ty) || 1; tx /= tl; ty /= tl; const f = i / (body.length - 1 || 1); const w = 4 + 6 * (1 - f) * (1 - f); Lf.push([x - ty * w, y + tx * w]); Rr.push([x + ty * w, y - tx * w]); }
    const outline = [...Lf, [bx + nx * 9, by + ny * 9], [ex, ey], [bx - nx * 9, by - ny * 9], ...Rr.reverse()];
    const rp = (P, r) => { const n = P.length; let s = ''; for (let i = 0; i < n; i++) { const p0 = P[(i - 1 + n) % n], p1 = P[i], p2 = P[(i + 1) % n]; const v1x = p0[0] - p1[0], v1y = p0[1] - p1[1], v2x = p2[0] - p1[0], v2y = p2[1] - p1[1]; const l1 = Math.hypot(v1x, v1y) || 1, l2 = Math.hypot(v2x, v2y) || 1; const rr = Math.min(r, l1 / 2, l2 / 2); const ax = p1[0] + v1x / l1 * rr, ay = p1[1] + v1y / l1 * rr; const bx2 = p1[0] + v2x / l2 * rr, by2 = p1[1] + v2y / l2 * rr; s += (i === 0 ? `M ${ax} ${ay} ` : `L ${ax} ${ay} `) + `Q ${p1[0]} ${p1[1]} ${bx2} ${by2} `; } return s + 'Z'; };
    return rp(outline, 8);
  }
  if (shape === 'ballpoint') {
    // esferográfica: espessura constante, pequenos desvios de mão, curva rápida
    const h = hashId(seed || d); const j = (k) => (((h >> k) & 7) - 3.5) * 0.9; const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    return `M ${x1} ${y1} C ${x1 + (x2 - x1) * 0.4 + j(0)} ${y1 + j(2)} ${mx + j(4)} ${my + j(6)} ${mx} ${my} S ${x1 + (x2 - x1) * 0.75 + j(8)} ${y2 + j(10)} ${x2} ${y2}`;
  }
  if (shape === 'hand') { const h = hashId(seed || d); const j = (k) => (((h >> k) & 7) - 3.5) * 1.6; const mx = (x1 + x2) / 2, my = (y1 + y2) / 2; return `M ${x1} ${y1} Q ${mx + j(0)} ${my + j(3) - 6} ${mx} ${my} T ${x2} ${y2}`; }
  const horiz = horiz0;
  if (shape === 'round') { const r = Math.min(18, Math.abs(MX - x1), Math.abs(x2 - MX), Math.abs(MY - y1), Math.abs(y2 - MY), Math.abs(y2 - y1) / 2, Math.abs(x2 - x1) / 2); if (r < 3) return horiz ? `M ${x1} ${y1} L ${MX} ${y1} L ${MX} ${y2} L ${x2} ${y2}` : `M ${x1} ${y1} L ${x1} ${MY} L ${x2} ${MY} L ${x2} ${y2}`; const sx = Math.sign(x2 - x1) || 1, sy = Math.sign(y2 - y1) || 1; if (horiz) { const mx = MX; if (Math.abs(y2 - y1) < 1) return `M ${x1} ${y1} L ${x2} ${y2}`; return `M ${x1} ${y1} L ${mx - r * sx} ${y1} Q ${mx} ${y1} ${mx} ${y1 + r * sy} L ${mx} ${y2 - r * sy} Q ${mx} ${y2} ${mx + r * sx} ${y2} L ${x2} ${y2}`; } const my = MY; if (Math.abs(x2 - x1) < 1) return `M ${x1} ${y1} L ${x2} ${y2}`; return `M ${x1} ${y1} L ${x1} ${my - r * sy} Q ${x1} ${my} ${x1 + r * sx} ${my} L ${x2 - r * sx} ${my} Q ${x2} ${my} ${x2} ${my + r * sy} L ${x2} ${y2}`; }
  if (shape === 'elbow') { return horiz ? `M ${x1} ${y1} L ${MX} ${y1} L ${x2} ${y2}` : `M ${x1} ${y1} L ${x1} ${MY} L ${x2} ${y2}`; }
  if (shape === 'taper') { return d; }
  if (shape === 'arc') { const dx = x2 - x1, dy = y2 - y1; const dist = Math.hypot(dx, dy); const r = dist * 1.1; return `M ${x1} ${y1} A ${r} ${r} 0 0 ${horiz ? (dy >= 0 ? 1 : 0) : (dx >= 0 ? 0 : 1)} ${x2} ${y2}`; }
  if (shape === 's') { const mx = (x1 + x2) / 2, my = (y1 + y2) / 2; return horiz ? `M ${x1} ${y1} C ${x1 + (x2 - x1) * 0.9} ${y1} ${x1 + (x2 - x1) * 0.1} ${y2} ${x2} ${y2}` : `M ${x1} ${y1} C ${x1} ${y1 + (y2 - y1) * 0.9} ${x2} ${y1 + (y2 - y1) * 0.1} ${x2} ${y2}`; }
  return d;
}

const LINE_SHAPES = [
  { id: 'marker', label: 'Canetinha', d: 'M2 22 C 14 24 22 4 38 6' },
  { id: 'fatarrow', label: 'Seta gorda', d: 'M2 22 C 14 22 20 8 32 6 M28 3 L 36 5 L 30 11' },
  { id: 'curve', label: 'Curva', d: 'M2 22 C 20 22 20 6 38 6' },
  { id: 's', label: 'Curva forte', d: 'M2 22 C 34 22 6 6 38 6' },
  { id: 'straight', label: 'Reta', d: 'M2 22 L 38 6' },
  { id: 'elbow', label: 'Diagonal', d: 'M2 22 L 28 22 L 38 6' },
  { id: 'ortho', label: 'Ortogonal', d: 'M2 22 L 20 22 L 20 6 L 38 6' },
  { id: 'round', label: 'Cantos redondos', d: 'M2 22 L 14 22 Q 20 22 20 16 L 20 12 Q 20 6 26 6 L 38 6' },
  { id: 'arc', label: 'Arco', d: 'M2 22 A 30 30 0 0 1 38 6' },
  { id: 'hand', label: 'À mão', d: 'M2 22 Q 12 26 20 15 T 38 6' },
  { id: 'quill', label: 'Pena', d: 'M2 22 C 14 22 22 8 38 6' },
];
// miniatura SVG de um estilo (para a galeria)
function thumb(S) {
  const bg = bgStyle(S); const bc = (i) => branchColor(S, i);
  const lc = (i) => (S.line.mode === 'branch' ? bc(i) : S.line.color);
  const box = (x, y, w, i) => {
    const b = S.box; const fill = b.fill; const col = b.bgColor === 'branch' ? bc(i) : b.bgColor; const bd = b.borderColor === 'branch' ? bc(i) : b.borderColor;
    if (fill === 'none') return `<rect x="${x}" y="${y}" width="${w}" height="10" fill="none"/>`;
    if (fill === 'underline') return `<line x1="${x}" y1="${y + 10}" x2="${x + w}" y2="${y + 10}" stroke="${S.line.mode === 'branch' ? bc(i) : S.text.color}" stroke-width="1.2"/>`;
    if (fill === 'highlight') return `<rect x="${x}" y="${y + 2}" width="${w}" height="7" fill="${bc(i)}"/>`;
    if (fill === 'watercolor') return `<ellipse cx="${x + w / 2}" cy="${y + 5}" rx="${w / 2 + 2}" ry="7" fill="${bc(i)}" opacity=".8"/>`;
    const r = typeof b.radius === 'number' ? Math.min(5, b.radius / 3) : 3;
    const sh = b.shadow === 'hard' ? `<rect x="${x + 1.5}" y="${y + 1.5}" width="${w}" height="10" fill="${bd}"/>` : '';
    return `${sh}<rect x="${x}" y="${y}" width="${w}" height="10" rx="${r}" fill="${fill === 'outline' ? S.bg.color : col}" stroke="${b.border ? bd : 'none'}" stroke-width="${Math.min(2, b.border)}"/>`;
  };
  const rootShape = S.root.shape === 'oval' ? `<ellipse cx="40" cy="30" rx="16" ry="10" fill="${S.root.bg}" stroke="#2a2a2a" stroke-width="1.5"/>` : S.root.shape === 'circle' ? `<circle cx="40" cy="30" r="12" fill="none" stroke="${S.ui.sel}" stroke-width="2"/>` : S.root.shape === 'none' ? `<line x1="24" y1="34" x2="56" y2="34" stroke="${S.root.fg}" stroke-width="2"/>` : `<rect x="22" y="22" width="36" height="14" rx="${S.root.shape === 'pill' ? 7 : Math.min(6, S.root.radius / 3)}" fill="${S.root.bg === 'transparent' ? S.text.color : S.root.bg}"/>`;
  const shape = S.line.shape; const line = (i, y) => { const x1 = 58, y1 = 29, x2 = 78, y2 = y + 5; const mx = (x1 + x2) / 2; const d = shape === 'straight' || shape === 'hand' || shape === 'quill' || shape === 'ballpoint' ? `M${x1} ${y1} L${x2} ${y2}` : shape === 'ortho' ? `M${x1} ${y1} H${mx} V${y2} H${x2}` : `M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2} ${y2}`; return `<path d="${d}" fill="none" stroke="${lc(i)}" stroke-width="${Math.min(2.5, S.line.width)}" ${S.line.dash ? 'stroke-dasharray="3 2"' : ''}/>`; };
  const pat = bg.backgroundImage !== 'none' ? `<rect width="120" height="60" fill="${S.bg.patternColor}" opacity=".35" mask="url(#m)"/>` : '';
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60" width="120" height="60"><rect width="120" height="60" fill="${S.bg.color}"/>${pat}${line(0, 8)}${line(1, 25)}${line(2, 42)}${rootShape}${box(78, 8, 34, 0)}${box(78, 25, 34, 1)}${box(78, 42, 34, 2)}<rect x="82" y="12" width="20" height="2" fill="${S.box.fill === 'highlight' || S.box.fill === 'none' ? S.text.color : S.box.bgColor === 'branch' && S.box.fill === 'solid' ? S.text.color : S.text.color}" opacity=".7"/><rect x="82" y="29" width="16" height="2" fill="${S.text.color}" opacity=".7"/><rect x="82" y="46" width="22" height="2" fill="${S.text.color}" opacity=".7"/></svg>`;
}
const thumbUrl = (S) => 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(thumb(S)).replace(/'/g, '%27').replace(/\(/g, '%28').replace(/\)/g, '%29');

const TRIBES = ['Todos', 'Estudo', 'Tech', 'Trabalho', 'Design', 'Arte', 'Planner', 'Bem-estar'];
const COMMUNITY = [
  { id: 'c1', name: 'Café & caderno', tribe: 'Estudo', visual: { base: 'caderno', bg: { color: '#f7f0e3', pattern: 'grid', patternColor: '#e3d6bf' } } },
  { id: 'c2', name: 'Vaporwave', tribe: 'Tech', visual: { base: 'neon', bg: { color: '#1a0b2e', pattern: 'grid', patternColor: 'rgba(255,113,206,.2)' }, palette: ['#ff71ce', '#01cdfe', '#05ffa1', '#b967ff', '#fffb96', '#ff71ce'] } },
  { id: 'c3', name: 'Suíço', tribe: 'Design', visual: { base: 'brutalista', box: { shadow: 'none', border: 2 }, line: { width: 2 }, text: { font: 'inter', caps: false, weight: 600 }, root: { bg: '#e30613', font: 'inter' } } },
  { id: 'c4', name: 'Diário de campo', tribe: 'Estudo', visual: { base: 'tinta', text: { font: 'lora' }, line: { shape: 'hand' } } },
  { id: 'c5', name: 'Reunião sóbria', tribe: 'Trabalho', visual: { base: 'corporativo', line: { shape: 'curve' }, root: { bg: '#111827' }, types: { on: false } } },
  { id: 'c6', name: 'Floresta', tribe: 'Bem-estar', visual: { base: 'selva', bg: { color: '#e6ebdc', pattern: 'paper', patternColor: 'rgba(60,80,40,.1)' } } },
  { id: 'c7', name: 'Matrix', tribe: 'Tech', visual: { base: 'terminal', line: { glow: true } } },
  { id: 'c8', name: 'Algodão doce', tribe: 'Planner', visual: { base: 'pastel', palette: ['oklch(0.86 0.08 350)', 'oklch(0.88 0.07 230)', 'oklch(0.9 0.07 300)', 'oklch(0.9 0.08 180)', 'oklch(0.92 0.08 90)', 'oklch(0.88 0.08 20)'] } },
  { id: 'c9', name: 'Revista', tribe: 'Trabalho', visual: { base: 'editorial', text: { font: 'inter', size: 14 } } },
  { id: 'c10', name: 'Shōnen', tribe: 'Arte', visual: { base: 'manga', bg: { pattern: 'halftone', patternColor: 'rgba(0,0,0,.25)' } } },
  { id: 'c11', name: 'Planta baixa', tribe: 'Design', visual: { base: 'blueprint', line: { shape: 'ortho', tip: 'arrow' } } },
  { id: 'c12', name: 'Giz colorido', tribe: 'Estudo', visual: { base: 'lousa', line: { mode: 'branch', dash: false }, palette: ['#ffd6a5', '#caffbf', '#9bf6ff', '#ffc6ff', '#fdffb6', '#bdb2ff'] } },
  { id: 'c13', name: 'Aquarela de domingo', tribe: 'Arte', visual: { base: 'aquarela', text: { font: 'caveat', size: 19 } } },
  { id: 'c14', name: 'Semana zen', tribe: 'Planner', visual: { base: 'pastel', bg: { color: '#f4efe9', pattern: 'dots', patternColor: '#e2d8cc' }, text: { font: 'lora', weight: 400 } } },
  { id: 'c15', name: 'Recreio', tribe: 'Estudo', visual: { base: 'recorte', line: { width: 5 } } },
];

Object.defineProperty(exports,'FONTS',{enumerable:true,get:()=>FONTS});
Object.defineProperty(exports,'FONT_LINK',{enumerable:true,get:()=>FONT_LINK});
Object.defineProperty(exports,'SELECAO',{enumerable:true,get:()=>SELECAO});
Object.defineProperty(exports,'corDaSelecao',{enumerable:true,get:()=>corDaSelecao});
Object.defineProperty(exports,'STYLES',{enumerable:true,get:()=>STYLES});
Object.defineProperty(exports,'STYLE_ORDER',{enumerable:true,get:()=>STYLE_ORDER});
Object.defineProperty(exports,'resolveStyle',{enumerable:true,get:()=>resolveStyle});
Object.defineProperty(exports,'fontCss',{enumerable:true,get:()=>fontCss});
Object.defineProperty(exports,'branchColor',{enumerable:true,get:()=>branchColor});
Object.defineProperty(exports,'bgStyle',{enumerable:true,get:()=>bgStyle});
Object.defineProperty(exports,'nodeBox',{enumerable:true,get:()=>nodeBox});
Object.defineProperty(exports,'readableText',{enumerable:true,get:()=>readableText});
Object.defineProperty(exports,'stylePalette',{enumerable:true,get:()=>stylePalette});
Object.defineProperty(exports,'edgeStroke',{enumerable:true,get:()=>edgeStroke});
Object.defineProperty(exports,'edgeWidth',{enumerable:true,get:()=>edgeWidth});
Object.defineProperty(exports,'reshape',{enumerable:true,get:()=>reshape});
Object.defineProperty(exports,'LINE_SHAPES',{enumerable:true,get:()=>LINE_SHAPES});
Object.defineProperty(exports,'thumb',{enumerable:true,get:()=>thumb});
Object.defineProperty(exports,'thumbUrl',{enumerable:true,get:()=>thumbUrl});
Object.defineProperty(exports,'TRIBES',{enumerable:true,get:()=>TRIBES});
Object.defineProperty(exports,'COMMUNITY',{enumerable:true,get:()=>COMMUNITY});

})(__m['lib/styles.js']);
__m['lib/visual-guardado.js'] = {};
(function(exports){
const { COMMUNITY, FONTS, STYLE_ORDER } = __m['lib/styles.js'];

const tem = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const objeto = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const escolhas = (...valores) => (v) => valores.includes(v);
const numero = (min, max) => (v) => Number.isFinite(v) && v >= min && v <= max;
const simNao = (v) => typeof v === 'boolean';
const fonte = (v) => typeof v === 'string' && tem(FONTS, v);
const componente = '[+-]?(?:[0-9]+(?:\\.[0-9]+)?|\\.[0-9]+)%?';
const rgb = new RegExp('^rgba?\\(\\s*' + componente + '(?:\\s*,\\s*' + componente + '){2,3}\\s*\\)$', 'i');
const moderna = new RegExp('^(?:rgb|rgba|hsl|hsla|oklch)\\(\\s*' + componente + '(?:\\s+' + componente + '){2}(?:\\s*/\\s*' + componente + ')?\\s*\\)$', 'i');
const corSegura = (v) => typeof v === 'string' && v.length <= 85 &&
  (/^#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(v) || rgb.test(v) || moderna.test(v));
const cor = (v) => corSegura(v) || v === 'transparent';
const corGalho = (v) => cor(v) || v === 'branch';
const talvez = (regra) => (v) => v === null || regra(v);

const CAMPOS = {
  bg: { color: cor, patternColor: cor, pattern: escolhas('none', 'dots', 'grid', 'lines', 'paper', 'noise', 'halftone', 'blueprint', 'squared', 'ruled', 'kraft') },
  line: {
    mode: escolhas('mono', 'branch', 'node', 'fixed'), color: cor, width: numero(0.1, 12), taper: simNao, dash: simNao, glow: simNao,
    shape: escolhas('curve', 's', 'straight', 'elbow', 'ortho', 'round', 'arc', 'hand', 'marker', 'quill', 'fatarrow'),
    tip: escolhas('none', 'dot', 'arrow'), shade: numero(0, 1),
  },
  box: {
    fill: escolhas('solid', 'outline', 'none', 'underline', 'highlight', 'watercolor', 'balloon', 'doodle', 'wavy', 'sketch'),
    bgColor: corGalho, borderColor: corGalho, radius: numero(0, 999), border: numero(0, 12), fit: simNao,
    borderStyle: escolhas('solid', 'dashed', 'double', 'hand'), shadow: escolhas('none', 'soft', 'hard', 'glow', 'paper'),
    textAlign: escolhas('left', 'center', 'right'),
  },
  text: {
    font: fonte, font1: talvez(fonte), size: numero(8, 72), size1: talvez(numero(8, 72)),
    weight: numero(100, 900), weight1: talvez(numero(100, 900)), caps: simNao, color: cor, muted: cor,
  },
  root: { bg: cor, fg: cor, radius: numero(0, 999), font: talvez(fonte), size: numero(8, 72), weight: numero(100, 900), shape: escolhas('box', 'pill', 'none', 'circle', 'oval') },
  types: { on: simNao, step: cor, stepBd: cor, stepFg: cor, example: cor, exampleBd: cor, proof: cor, proofBd: cor, substep: cor },
  ind: { stepNo: simNao, icons: simNao, aiDots: simNao, counts: simNao },
  ui: { dark: simNao, sel: cor },
  badge: { kind: escolhas('block', 'circle', 'hand', 'mono', 'stamp', 'pill', 'bracket', 'pen', 'caps') },
};

const idBase = (v) => v === 'manuscrito' ? 'pena' : STYLE_ORDER.includes(v) ? v : null;
const nomeVisual = (v) => typeof v === 'string' ? v.trim().slice(0, 180) : '';

// Só campos válidos do editor. Copia cada seção para servir também à duplicação.
function visualGuardado(v) {
  if (typeof v === 'string') return idBase(v);
  if (!objeto(v)) return null;
  const base = idBase(v.base ?? 'grafite');
  if (!base) return null;
  const limpo = { base };
  const origem = COMMUNITY.find((c) => c.id === v.origemDesign && c.visual.base === base);
  if (origem) limpo.origemDesign = origem.id;
  for (const [grupo, regras] of Object.entries(CAMPOS)) {
    if (!objeto(v[grupo])) continue;
    const ajustes = {};
    for (const [chave, aceita] of Object.entries(regras)) {
      if (tem(v[grupo], chave) && aceita(v[grupo][chave])) ajustes[chave] = v[grupo][chave];
    }
    if (Object.keys(ajustes).length) limpo[grupo] = ajustes;
  }
  if (Array.isArray(v.palette) && v.palette.length > 0 && v.palette.length <= 24 && v.palette.every(corSegura)) limpo.palette = [...v.palette];
  if (escolhas('clean', 'paint', 'chalk', 'terminal', 'comic', 'brutal', 'paper', 'neon', 'notebook', 'ink', 'quill', 'doodle', 'sketch')(v.family)) limpo.family = v.family;
  return limpo;
}

function camposDoVisual(item) {
  const visual = visualGuardado(item?.visual);
  if (!visual) return {};
  const visualNome = nomeVisual(item.visualNome);
  return visualNome ? { visual, visualNome } : { visual };
}

function assinaturaVisual(visual) {
  const v = visualGuardado(visual);
  if (v && typeof v === 'object' && Object.keys(v).length === 1) return JSON.stringify(v.base);
  return JSON.stringify(v);
}

function mudarVisualDoQuadro(quadro, novoVisual, novoNome) {
  const campos = camposDoVisual({ visual: novoVisual, visualNome: novoNome });
  if (assinaturaVisual(quadro.visual) === assinaturaVisual(campos.visual) && quadro.visualNome === campos.visualNome) return quadro;
  const { visual, visualNome, ...resto } = quadro;
  return { ...resto, ...campos };
}

Object.defineProperty(exports,'corSegura',{enumerable:true,get:()=>corSegura});
Object.defineProperty(exports,'nomeVisual',{enumerable:true,get:()=>nomeVisual});
Object.defineProperty(exports,'visualGuardado',{enumerable:true,get:()=>visualGuardado});
Object.defineProperty(exports,'camposDoVisual',{enumerable:true,get:()=>camposDoVisual});
Object.defineProperty(exports,'assinaturaVisual',{enumerable:true,get:()=>assinaturaVisual});
Object.defineProperty(exports,'mudarVisualDoQuadro',{enumerable:true,get:()=>mudarVisualDoQuadro});

})(__m['lib/visual-guardado.js']);
__m['lib/boards.js'] = {};
(function(exports){
// Quadros (kanban). Item próprio da tela inicial, ao lado dos mapas.
const { camposDoVisual, corSegura } = __m['lib/visual-guardado.js'];
const BOARD_TEMPLATES = [
  { id: 'kanban', name: 'Kanban simples', desc: 'A fazer, Fazendo, Feito', cols: [['A fazer', '#a1a1aa'], ['Fazendo', '#2f6fdb'], ['Feito', '#2f9e44', true]] },
  { id: 'review', name: 'Com revisão', desc: 'Aberto, Em andamento, Revisão, Feito', cols: [['Aberto', '#a1a1aa'], ['Em andamento', '#2f6fdb'], ['Revisão', '#d9a300'], ['Feito', '#2f9e44', true]] },
  { id: 'content', name: 'Produção de conteúdo', desc: 'Ideias, Roteiro, Gravação, Edição, Publicado', cols: [['Ideias', '#7c3aed'], ['Roteiro', '#2f6fdb'], ['Gravação', '#db2777'], ['Edição', '#d9a300'], ['Publicado', '#2f9e44', true]] },
  { id: 'blank', name: 'Em branco', desc: 'Uma coluna para começar', cols: [['Nova coluna', '#a1a1aa']] },
];

function makeBoard(tplId, uid, by, folder, title) {
  const t = BOARD_TEMPLATES.find((x) => x.id === tplId) || BOARD_TEMPLATES[0];
  return {
    id: uid('bd'), kind: 'board', title: title || (t.id === 'blank' ? 'Quadro sem título' : t.name), author: by || '', folder: folder || null, tags: [],
    sections: t.cols.map(([name, color, done]) => ({ id: uid('sc'), name, color, limit: null, doneAt100: !!done, collapsed: false, autos: [] })),
    cards: [], defaultFor: [], share: { link: false, people: [] }, updatedAt: Date.now(), deletedAt: null,
  };
}

function sampleBoards(uid) {
  const b = makeBoard('review', uid, 'Ana Souza', null, 'Lançamento do curso');
  b.tags = ['lançamento'];
  return [b];
}

function isBoard(item) { return !!item && item.kind === 'board'; }

function boardStats(b) {
  const bySec = {}; (b.sections || []).forEach((s) => { bySec[s.id] = 0; });
  (b.cards || []).forEach((c) => { if (bySec[c.section] != null) bySec[c.section]++; });
  return { total: (b.cards || []).length, bySec };
}

const COL_COLORS = ['#a1a1aa', '#2f6fdb', '#2f9e44', '#d9a300', '#db2777', '#7c3aed'];
const OWN_KEYS = ['text', 'note', 'owner', 'due', 'start', 'priority', 'progress', 'progressManual', 'prevProgress', 'checklist', 'comments', 'subtasks', 'time', 'watchers'];
const emptyOwn = (text) => ({ text: text || '', note: '', owner: '', due: '', start: '', priority: '', progress: 0, progressManual: false, prevProgress: null, checklist: [], comments: [], subtasks: [], time: null, watchers: [] });

function cardsOf(b, sectionId, opts = {}) {
  return (b.cards || []).filter((c) => c.section === sectionId && (opts.showArchived || !c.archived)).sort((x, y) => (x.order || 0) - (y.order || 0));
}
// data: { own } para cartão solto ou { ref: { mapId, nodeId } } para ligado. O novo cartão fica no fim de b.cards.
function addCard(b, sectionId, data, uid, by) {
  const col = cardsOf(b, sectionId, { showArchived: true }); const order = col.length ? Math.max(...col.map((c) => c.order || 0)) + 1 : 0;
  const card = { id: uid('cd'), section: sectionId, order, archived: false, tags: [], ref: data.ref || null, own: data.ref ? null : { ...emptyOwn(), ...(data.own || {}) }, createdAt: Date.now(), by: by || '' };
  return { ...b, cards: [...(b.cards || []), card] };
}
function moveCard(b, cardId, toSection, toIndex) {
  const c = (b.cards || []).find((x) => x.id === cardId); if (!c || !b.sections.some((s) => s.id === toSection)) return { board: b, enteredSection: null };
  const from = c.section; const dest = cardsOf(b, toSection, { showArchived: true }).filter((x) => x.id !== cardId);
  const i = Math.max(0, Math.min(toIndex == null ? dest.length : toIndex, dest.length)); dest.splice(i, 0, c);
  const ord = {}; dest.forEach((x, k) => { ord[x.id] = k; });
  if (from !== toSection) cardsOf(b, from, { showArchived: true }).filter((x) => x.id !== cardId).forEach((x, k) => { ord[x.id] = k; });
  const cards = b.cards.map((x) => (x.id in ord ? { ...x, order: ord[x.id], section: x.id === cardId ? toSection : x.section } : x));
  return { board: { ...b, cards }, enteredSection: from !== toSection ? toSection : null };
}
function updateCardOwn(b, cardId, patch) {
  const p = {}; OWN_KEYS.forEach((k) => { if (k in patch) p[k] = patch[k]; });
  return { ...b, cards: b.cards.map((c) => (c.id === cardId && c.own ? { ...c, own: { ...c.own, ...p } } : c)) };
}
function archiveCard(b, cardId, on) { return { ...b, cards: b.cards.map((c) => (c.id === cardId ? { ...c, archived: !!on } : c)) }; }
function deleteCard(b, cardId) { return { ...b, cards: (b.cards || []).filter((c) => c.id !== cardId) }; }
function addSection(b, afterId, uid) {
  const s = { id: uid('sc'), name: 'Nova coluna', color: COL_COLORS[0], limit: null, doneAt100: false, collapsed: false, autos: [] };
  const i = b.sections.findIndex((x) => x.id === afterId); const sections = [...b.sections]; sections.splice(i < 0 ? sections.length : i + 1, 0, s);
  return { ...b, sections };
}
function updateSection(b, id, patch) {
  const p = { ...patch }; if ('name' in p) { p.name = String(p.name || '').trim(); if (!p.name) delete p.name; }
  if ('limit' in p) p.limit = p.limit === '' || p.limit == null || isNaN(+p.limit) ? null : Math.max(0, Math.round(+p.limit));
  return { ...b, sections: b.sections.map((s) => (s.id === id ? { ...s, ...p } : s)) };
}
function moveSection(b, id, toIndex) {
  const s = b.sections.find((x) => x.id === id); if (!s) return b; const rest = b.sections.filter((x) => x.id !== id);
  rest.splice(Math.max(0, Math.min(toIndex, rest.length)), 0, s); return { ...b, sections: rest };
}
function deleteSection(b, id) {
  if (b.sections.length <= 1) return b; const rest = b.sections.filter((x) => x.id !== id); if (rest.length === b.sections.length) return b;
  const to = rest[0].id; let base = cardsOf(b, to, { showArchived: true }).length;
  const moved = cardsOf(b, id, { showArchived: true }); const ord = {}; moved.forEach((c) => { ord[c.id] = base++; });
  return { ...b, sections: rest, cards: b.cards.map((c) => (c.id in ord ? { ...c, section: to, order: ord[c.id] } : c)) };
}
function overLimit(b, sectionId) { const s = b.sections.find((x) => x.id === sectionId); return !!s && s.limit != null && cardsOf(b, sectionId).length > s.limit; }

// Leitura unificada: mesmo formato para cartão ligado (verdade no nó) e solto (verdade em card.own).
function cardView(card, maps, F) {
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
function chkProgress(list) { return list.length ? Math.round(list.filter((x) => x.done).length / list.length * 100) : null; }

// Automações por coluna: devolve o patch a aplicar quando um cartão entra na coluna.
const AUTO_LABELS = { done: 'Marcar concluída', owner: 'Definir responsável', due: 'Definir prazo' };
function runAutos(section, view, now = new Date()) {
  const p = {}; const msgs = [];
  (section && section.autos || []).forEach((r) => {
    if (r.type === 'done' && (view.progress || 0) < 100) { p.progress = 100; p.prevProgress = view.progress || 0; msgs.push('marcado como concluído'); }
    if (r.type === 'owner' && r.value && view.owner !== r.value) { p.owner = r.value; msgs.push('responsável ' + r.value); }
    if (r.type === 'due' && r.value !== '' && r.value != null) { const d = new Date(now.getTime() + Math.max(0, +r.value || 0) * 864e5); const s = d.toLocaleDateString('sv'); p.due = s; msgs.push('prazo definido para ' + s.slice(8, 10) + '/' + s.slice(5, 7)); }
  });
  return { patch: p, msg: msgs.join(' · ') };
}
// Linhas para CSV/XLSX e arquivo nativo do quadro. Cartões ligados viram soltos com o conteúdo atual.
function boardRows(b, maps, F) {
  const out = []; b.sections.forEach((s) => cardsOf(b, s.id, { showArchived: true }).forEach((c) => { const v = cardView(c, maps, F); if (v.hidden) return;
    out.push([s.name, v.text, v.owner, v.start, v.due, v.progress, v.priority ? v.priority.toUpperCase() : '', v.checklist.filter((x) => x.done).length + '/' + v.checklist.length, v.archived ? 'Sim' : 'Não', v.linked ? v.mapTitle : '', (v.tags || []).join(', '), (v.note || '').replace(/\n/g, ' ')]); }));
  return { header: ['Coluna', 'Título', 'Responsável', 'Início', 'Prazo', 'Progresso (%)', 'Prioridade', 'Checklist', 'Arquivado', 'Mapa de origem', 'Tags', 'Nota'], rows: out };
}
function boardCsv(b, maps, F) {
  const { header, rows } = boardRows(b, maps, F); const q = (x) => { const s = String(x == null ? '' : x); return /[",;\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
  return '\ufeff' + [header, ...rows].map((r) => r.map(q).join(';')).join('\r\n');
}
function boardJson(b, maps, F) {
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

function boardFromJson(p, uid, by, folder) {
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

function setCardTags(b, cardId, tags) { const clean = [...new Set((tags || []).map((t) => String(t).trim().toLowerCase()).filter(Boolean))].slice(0, 10); return { ...b, cards: b.cards.map((c) => (c.id === cardId ? { ...c, tags: clean } : c)) }; }
function boardTags(b) { return [...new Set((b.cards || []).flatMap((c) => c.tags || []))].sort(); }

function logCard(b, cardId, by, text) { return { ...b, cards: b.cards.map((c) => (c.id === cardId ? { ...c, activity: [{ by: by || 'Alguém', text, at: Date.now() }, ...(c.activity || [])].slice(0, 50) } : c)) }; }
const REL_TYPES = { blocks: 'Bloqueia', blockedBy: 'Bloqueada por', related: 'Relacionada a' };
const REL_INV = { blocks: 'blockedBy', blockedBy: 'blocks', related: 'related' };
function addRelation(b, aId, type, bId) {
  if (!REL_INV[type] || aId === bId) return b;
  const put = (c, t, other) => ({ ...c, relations: [...(c.relations || []).filter((r) => r.cardId !== other), { type: t, cardId: other }] });
  return { ...b, cards: b.cards.map((c) => (c.id === aId ? put(c, type, bId) : c.id === bId ? put(c, REL_INV[type], aId) : c)) };
}
function removeRelation(b, aId, bId) { return { ...b, cards: b.cards.map((c) => (c.id === aId || c.id === bId ? { ...c, relations: (c.relations || []).filter((r) => r.cardId !== (c.id === aId ? bId : aId)) } : c)) }; }
function timeTotal(time, now = Date.now()) { if (!time) return 0; return (time.total || 0) + (time.runStart ? now - time.runStart : 0); }
function fmtDur(ms) { const s = Math.floor(ms / 1000); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60; return (h ? h + ':' + String(m).padStart(2, '0') : String(m)) + ':' + String(x).padStart(2, '0'); }

Object.defineProperty(exports,'BOARD_TEMPLATES',{enumerable:true,get:()=>BOARD_TEMPLATES});
Object.defineProperty(exports,'makeBoard',{enumerable:true,get:()=>makeBoard});
Object.defineProperty(exports,'sampleBoards',{enumerable:true,get:()=>sampleBoards});
Object.defineProperty(exports,'isBoard',{enumerable:true,get:()=>isBoard});
Object.defineProperty(exports,'boardStats',{enumerable:true,get:()=>boardStats});
Object.defineProperty(exports,'COL_COLORS',{enumerable:true,get:()=>COL_COLORS});
Object.defineProperty(exports,'emptyOwn',{enumerable:true,get:()=>emptyOwn});
Object.defineProperty(exports,'cardsOf',{enumerable:true,get:()=>cardsOf});
Object.defineProperty(exports,'addCard',{enumerable:true,get:()=>addCard});
Object.defineProperty(exports,'moveCard',{enumerable:true,get:()=>moveCard});
Object.defineProperty(exports,'updateCardOwn',{enumerable:true,get:()=>updateCardOwn});
Object.defineProperty(exports,'archiveCard',{enumerable:true,get:()=>archiveCard});
Object.defineProperty(exports,'deleteCard',{enumerable:true,get:()=>deleteCard});
Object.defineProperty(exports,'addSection',{enumerable:true,get:()=>addSection});
Object.defineProperty(exports,'updateSection',{enumerable:true,get:()=>updateSection});
Object.defineProperty(exports,'moveSection',{enumerable:true,get:()=>moveSection});
Object.defineProperty(exports,'deleteSection',{enumerable:true,get:()=>deleteSection});
Object.defineProperty(exports,'overLimit',{enumerable:true,get:()=>overLimit});
Object.defineProperty(exports,'cardView',{enumerable:true,get:()=>cardView});
Object.defineProperty(exports,'chkProgress',{enumerable:true,get:()=>chkProgress});
Object.defineProperty(exports,'AUTO_LABELS',{enumerable:true,get:()=>AUTO_LABELS});
Object.defineProperty(exports,'runAutos',{enumerable:true,get:()=>runAutos});
Object.defineProperty(exports,'boardRows',{enumerable:true,get:()=>boardRows});
Object.defineProperty(exports,'boardCsv',{enumerable:true,get:()=>boardCsv});
Object.defineProperty(exports,'boardJson',{enumerable:true,get:()=>boardJson});
Object.defineProperty(exports,'boardFromJson',{enumerable:true,get:()=>boardFromJson});
Object.defineProperty(exports,'setCardTags',{enumerable:true,get:()=>setCardTags});
Object.defineProperty(exports,'boardTags',{enumerable:true,get:()=>boardTags});
Object.defineProperty(exports,'logCard',{enumerable:true,get:()=>logCard});
Object.defineProperty(exports,'REL_TYPES',{enumerable:true,get:()=>REL_TYPES});
Object.defineProperty(exports,'addRelation',{enumerable:true,get:()=>addRelation});
Object.defineProperty(exports,'removeRelation',{enumerable:true,get:()=>removeRelation});
Object.defineProperty(exports,'timeTotal',{enumerable:true,get:()=>timeTotal});
Object.defineProperty(exports,'fmtDur',{enumerable:true,get:()=>fmtDur});

})(__m['lib/boards.js']);
__m['lib/quadro-por-estilo/pecas.js'] = {};
(function(exports){
// As peças que a fórmula (../estilo-quadro.js) e os arquivos de estilo usam: contas de cor e sinais prontos.
// Toda cor entra em qualquer formato que o editor guarda (hex, rgb, hsl, oklch) e sai em hex, já opaca.

const limitar = (v, a, b) => Math.min(b, Math.max(a, v));
const numeros = (t) => t.slice(t.indexOf('(') + 1, -1).split(/[\s,/]+/).filter(Boolean);
const fracao = (v, inteiro) => (v.endsWith('%') ? parseFloat(v) / 100 : parseFloat(v) / inteiro);
const paraLinear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const deLinear = (v) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);

function deOklab([L, a, b]) {
  const [l, m, s] = [L + 0.3963377774 * a + 0.2158037573 * b, L - 0.1055613458 * a - 0.0638541728 * b, L - 0.0894841775 * a - 1.291485548 * b].map((v) => v ** 3);
  return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s]
    .map((v) => limitar(deLinear(limitar(v, 0, 1)), 0, 1));
}
function paraOklab([r0, g0, b0]) {
  const [r, g, b] = [r0, g0, b0].map(paraLinear);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}

/** [r, g, b, opacidade], de 0 a 1; `null` quando não é uma cor. */
function ler(cor) {
  if (typeof cor !== 'string') return null;
  const t = cor.trim().toLowerCase();
  if (t === 'transparent') return [0, 0, 0, 0];
  const hex = /^#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/.exec(t)?.[1];
  let lida = null;
  if (hex) {
    const pares = hex.length < 6 ? [...hex].map((c) => c + c) : hex.match(/../g);
    lida = pares.map((p) => parseInt(p, 16) / 255);
  } else if (/^(rgba?|hsla?|oklch)\(.*\)$/.test(t)) {
    const [x, y, z, o = '1'] = numeros(t);
    if (z === undefined) return null;
    if (t.startsWith('rgb')) lida = [fracao(x, 255), fracao(y, 255), fracao(z, 255)];
    else if (t.startsWith('oklch')) {
      const c = y.endsWith('%') ? parseFloat(y) * 0.004 : parseFloat(y);
      const h = (parseFloat(z) * Math.PI) / 180;
      lida = deOklab([fracao(x, 1), c * Math.cos(h), c * Math.sin(h)]);
    } else {
      const [h, s, l] = [((parseFloat(x) % 360) + 360) % 360, fracao(y, 100), fracao(z, 100)];
      const canal = (n) => { const k = (n + h / 30) % 12; return l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1)); };
      lida = [canal(0), canal(8), canal(4)];
    }
    lida.push(fracao(o, 1));
  }
  if (!lida || lida.some((v) => !Number.isFinite(v))) return null;
  return [...lida.slice(0, 3), lida[3] ?? 1].map((v) => limitar(v, 0, 1));
}
const hexDe = (c) => '#' + c.slice(0, 3).map((v) => Math.round(limitar(v, 0, 1) * 255).toString(16).padStart(2, '0')).join('');

/** A cor como aparece por cima de um fundo opaco (resolve a transparência). */
function sobre(cor, fundo) {
  const c = ler(cor); const f = ler(fundo) || [1, 1, 1, 1];
  if (!c) return hexDe(f);
  return hexDe([0, 1, 2].map((i) => c[i] * c[3] + f[i] * (1 - c[3])));
}
/** A mesma cor com transparência, para sombra e brilho. */
function comAlfa(cor, opacidade) {
  const c = ler(cor) || [0, 0, 0, 1];
  return `rgba(${c.slice(0, 3).map((v) => Math.round(v * 255)).join(',')},${opacidade})`;
}
/** `parte` (0 a 1) de `outra` dentro de `cor`. */
function misturar(cor, outra, parte) {
  const [a, b] = [paraOklab(ler(cor) || [1, 1, 1]), paraOklab(ler(outra) || [1, 1, 1])];
  return hexDe(deOklab(a.map((v, i) => v + (b[i] - v) * parte)));
}
/** Muda só a claridade (-1 a 1) e, se pedido, a força da cor: o papel escurece sem virar cinza. */
function tom(cor, claridade, forca = 1) {
  const lida = ler(cor) || [1, 1, 1]; const [L, a, b] = paraOklab(lida);
  const em = (l) => hexDe(deOklab([limitar(l, 0, 1), a * forca, b * forca]));
  // Perto do preto, um passo pequeno arredonda de volta para a mesma cor: ele cresce até a cor sair do lugar.
  let alvo = L + claridade; let c = em(alvo);
  if (claridade) for (const parada = hexDe(lida); c === parada && alvo > 0 && alvo < 1;) { alvo += claridade; c = em(alvo); }
  return c;
}
const claridade = (cor) => paraOklab(ler(cor) || [1, 1, 1])[0];
function viveza(cor) { const [, a, b] = paraOklab(ler(cor) || [1, 1, 1]); return Math.hypot(a, b); }
/** A direção da cor na roda, em graus (vermelho perto de 25, verde de 145, azul de 260). */
function matiz(cor) { const [, a, b] = paraOklab(ler(cor) || [1, 1, 1]); return ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360; }
/** O quanto duas cores se distinguem a olho (0 a 1): claridade e tom juntos. */
function distancia(a, b) { const [x, y] = [paraOklab(ler(a)), paraOklab(ler(b))]; return Math.hypot(...x.map((v, i) => v - y[i])); }
const luz = (cor) => { const [r, g, b] = (ler(cor) || [1, 1, 1]).map(paraLinear); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
function contraste(a, b) { const [x, y] = [luz(a), luz(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); }
/** A cor pedida, levada ao claro ou ao escuro só o quanto falta para ler sobre todos os fundos. */
function legivel(cor, fundos, minimo) {
  const pior = (c) => Math.min(...fundos.map((f) => contraste(c, f)));
  if (pior(cor) >= minimo) return cor;
  const alvo = pior('#ffffff') > pior('#000000') ? '#ffffff' : '#000000';
  for (let p = 0.04; p < 1; p += 0.04) { const c = misturar(cor, alvo, p); if (pior(c) >= minimo) return c; }
  return alvo;
}

/** Como `legivel`, sem perder a força da cor: o laranja clareia para laranja vivo, e não para salmão. */
function avivar(cor, fundos, minimo) {
  const pior = (c) => Math.min(...fundos.map((f) => contraste(c, f)));
  const passo = pior('#ffffff') > pior('#000000') ? 0.02 : -0.02;
  for (let i = 0; i < 20; i++) { const c = tom(cor, passo * i); if (pior(c) >= minimo) return c; }
  return legivel(cor, fundos, minimo);
}

// ---------- os sinais prontos ----------
// Cada um devolve o grupo `sinal` inteiro da receita. `tintas` são as cores que passam por trás do texto: a fórmula confere a
// leitura também sobre elas. `folga` é quanto o desenho sai do cartão, à direita e embaixo, em px. `lista` é o mesmo sinal na linha
// da Lista, e `previa`, na miniatura.

/** Um traço que estica com o cartão sem engrossar. `d` é um caminho de SVG numa folha de 100 por 100. */
const desenho = (d, cor, px, opacidade = 1) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none"><path d="${d}" fill="none" stroke="${cor}" stroke-opacity="${opacidade}" stroke-width="${px}" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>`,
)}") 0 0/100% 100% no-repeat`;

/** Linha embaixo do título (Livro, Editorial). */
const sublinhado = (cor, px = 1) => ({ linha: `${px}px solid ${cor}` });
/** Para `lista.regua`: a linha embaixo dos nomes das colunas da Lista, do começo ao fim do texto (o recuo é 14 de cada lado). */
const regua = (cor, px = 1) => `linear-gradient(${cor} 0 0) center bottom/calc(100% - 28px) ${px}px no-repeat`;
/** Marca-texto atrás de cada linha do título (Caderno). */
const marcaTexto = (cor) => ({ marca: `linear-gradient(transparent 16%,${cor} 16% 90%,transparent 90%)`, tintas: [cor] });
/** Aguada de borda irregular, clara no meio e carregada na beira (Aquarela). `papel` é o fundo do cartão. */
const mancha = (cor, papel) => {
  const [claro, medio] = [misturar(cor, papel, 0.62), misturar(cor, papel, 0.25)];
  const aguada = (em) => `radial-gradient(ellipse 85% 110% at ${em},${claro} 0%,${medio} 62%,${cor} 100%)`;
  return {
    antes: { margem: '3px 3px 4px 4px', fundo: aguada('38% 42%'), raio: '14% 20% 11% 6%/34% 40% 24% 15%', alterna: true },
    tintas: [cor],
    lista: `radial-gradient(ellipse 340px 90% at 120px 52%,${medio} 0%,${claro} 62%,transparent 100%)`,
    previa: { imagem: aguada('38% 42%') },
  };
};
/** Segunda passada da caneta: solta 3 px de dois lados, por dentro dos outros dois, e passa do ponto na emenda (Rabisco). */
const segundoTraco = (cor, px = 1.2, contorno = 0) => ({
  depois: {
    margem: `${-3 - contorno}px 1px 2px ${-3 - contorno}px`, alterna: true,
    fundo: desenho('M2.4 26C1 15 1.6 3 8 1.8C32 .8 66 3.2 91 1.6C98 1.4 99.2 9 98.8 22C98 46 99.4 66 98.6 82C98.2 95 95 98.4 89 98.2C60 99.2 34 96.8 9 98.6C2.4 98.4 .8 91 1.2 78C2 56 .6 34 1.6 16C2.2 8 5 4.4 13 4.6', cor, px, 0.7),
  },
  previa: { sombra: `-1px -1px 0 0 ${comAlfa(cor, 0.5)}` },
});
/** Contorno à mão fora do lugar, como a cor que escapa do traço (Sketchnote). */
const deslocado = (cor, px = 1.5, passo = 3) => ({
  depois: {
    margem: `${passo - 1}px ${-passo - 1}px ${-passo - 1}px ${passo - 1}px`, alterna: true,
    fundo: desenho('M.7 13C.7 4 2 2 5.4 1.8C34 1 67 2.6 95 1.6C98.6 1.6 99.2 4 99.1 11C98.7 38 99.4 64 99 87C99 95.6 98 98.2 94.6 98.2C64 97.4 34 99 5 98.2C1.6 98 .9 95.4 1 88C1.3 60 .6 32 1 7C1 4 .9 2.4 1.1 1', cor, px),
  },
  folga: [passo, passo],
  previa: { sombra: `1.5px 1.5px 0 -.5px var(--q-cartao),1.5px 1.5px 0 .5px ${cor}` },
});
/** Pó de giz (Quadro negro). */
const giz = (cor) => ({ imagem: `radial-gradient(${comAlfa(cor, 0.1)} .7px,transparent 1px) 0 0/5px 5px,radial-gradient(${comAlfa(cor, 0.07)} .6px,transparent .9px) 2px 3px/9px 9px` });
/** Fibra de papel (Papel e pena). */
const papel = (cor) => ({ imagem: `radial-gradient(${comAlfa(cor, 0.13)} .6px,transparent .8px) 0 0/7px 7px,radial-gradient(${comAlfa(cor, 0.1)} .5px,transparent .7px) 3px 4px/11px 11px` });
/** Papel-cartão listrado, preso com um pedaço de fita no alto (Mural de cartolina). */
const fita = (cor = 'rgba(255,252,240,.62)') => ({
  imagem: 'repeating-linear-gradient(0deg,transparent 0 3px,rgba(255,255,255,.07) 3px 4px)',
  antes: { margem: '-5px auto auto calc(50% - 20px)', largura: '40px', altura: '10px', giro: 'rotate(-2deg)', alterna: true, fundo: `repeating-linear-gradient(90deg,rgba(255,255,255,.28) 0 4px,transparent 4px 8px),${cor}`, sombra: '0 1px 1px rgba(60,40,20,.16)' },
});
/** Rabicho de balão de fala, que abre o contorno de baixo do cartão (Mangá). */
const balao = (borda, fundo, px) => {
  const [alto, y] = [px + 9, 1 + px / 2];
  const x = (lado) => lado + ((5 - lado) * y) / alto; // onde cada lado do rabicho cruza o meio do contorno
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="20" height="${alto + 3}"><path d="M2 0 5 ${alto} 17 0Z" fill="${fundo}"/><path d="M${x(2)} ${y} 5 ${alto} ${x(17)} ${y}" fill="none" stroke="${borda}" stroke-width="${px}" stroke-linejoin="round"/></svg>`;
  return { antes: { margem: `auto auto ${-(alto + 2)}px 20px`, largura: '20px', altura: `${alto + 3}px`, fundo: `url("data:image/svg+xml,${encodeURIComponent(svg)}") no-repeat` }, folga: [0, 5] };
};

Object.defineProperty(exports,'ler',{enumerable:true,get:()=>ler});
Object.defineProperty(exports,'sobre',{enumerable:true,get:()=>sobre});
Object.defineProperty(exports,'comAlfa',{enumerable:true,get:()=>comAlfa});
Object.defineProperty(exports,'misturar',{enumerable:true,get:()=>misturar});
Object.defineProperty(exports,'tom',{enumerable:true,get:()=>tom});
Object.defineProperty(exports,'claridade',{enumerable:true,get:()=>claridade});
Object.defineProperty(exports,'viveza',{enumerable:true,get:()=>viveza});
Object.defineProperty(exports,'matiz',{enumerable:true,get:()=>matiz});
Object.defineProperty(exports,'distancia',{enumerable:true,get:()=>distancia});
Object.defineProperty(exports,'contraste',{enumerable:true,get:()=>contraste});
Object.defineProperty(exports,'legivel',{enumerable:true,get:()=>legivel});
Object.defineProperty(exports,'avivar',{enumerable:true,get:()=>avivar});
Object.defineProperty(exports,'desenho',{enumerable:true,get:()=>desenho});
Object.defineProperty(exports,'sublinhado',{enumerable:true,get:()=>sublinhado});
Object.defineProperty(exports,'regua',{enumerable:true,get:()=>regua});
Object.defineProperty(exports,'marcaTexto',{enumerable:true,get:()=>marcaTexto});
Object.defineProperty(exports,'mancha',{enumerable:true,get:()=>mancha});
Object.defineProperty(exports,'segundoTraco',{enumerable:true,get:()=>segundoTraco});
Object.defineProperty(exports,'deslocado',{enumerable:true,get:()=>deslocado});
Object.defineProperty(exports,'giz',{enumerable:true,get:()=>giz});
Object.defineProperty(exports,'papel',{enumerable:true,get:()=>papel});
Object.defineProperty(exports,'fita',{enumerable:true,get:()=>fita});
Object.defineProperty(exports,'balao',{enumerable:true,get:()=>balao});

})(__m['lib/quadro-por-estilo/pecas.js']);
__m['lib/quadro-por-estilo/grafite.js'] = {};
(function(exports){
// Grafite, no quadro. A marca é o preto da ideia central: em bloco no cabeçalho de cada coluna e em barra, à esquerda, nas linhas da
// Lista, como na caixa de resultado do mapa. Nada mais ganha preto. A coluna recua, nos cinzas do mapa, e o cartão fica como a
// fórmula o faz: branco, com o contorno e a sombra da caixa do mapa.
const { avivar, ler, misturar } = __m['lib/quadro-por-estilo/pecas.js'];

const barra = (cor) => `linear-gradient(${cor},${cor}) 0 0/4px 100% no-repeat`;

const receita = ({ S, base }) => {
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá um bloco: aí vale a fórmula.
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  // De coluna a coluna são 294 px, 14 vezes 21: todo vão mostra a mesma fileira de pontos, a 1 px do meio dele. Na altura, o 7
  // põe a primeira fileira no meio do respiro acima das colunas, sem encostar na faixa. O centro em número inteiro dá o ponto do mapa;
  // na metade do pixel, ele sairia mais fraco.
  const pontos = S.bg.pattern === 'dots' ? { padrao: `radial-gradient(circle at 12px 7px,${S.bg.patternColor} 1px,transparent 1px)`, tamanho: '21px 21px' } : {};
  // Os dados saem do texto e do cartão, e não de um cinza escrito à mão: acompanham a cor que a pessoa puser em qualquer dos dois.
  const papel = base.cartao.fundo;
  const cinza = misturar(S.text.color, papel, 0.28);
  return {
    area: pontos,
    coluna: { fundo: '#f4f4f5', borda: '#e4e4e7' },
    // O canto do bloco é o dos cartões, logo embaixo e na mesma largura: o da ideia central (22) faria uma pílula nesta altura.
    cabecalho: emBloco ? { fundo: S.root.bg, texto: S.root.fg, margem: 9, raio: Math.min(Math.max(9, base.cartao.raio), base.cabecalho.raio) } : {},
    nome: { tamanho: base.nome.tamanho + 1 }, // 14 px, como o título do cartão; acompanha a letra e o tamanho que a pessoa puser
    // O círculo do responsável fica atrás do título; dele sai a cor do botão "Adicionar", que mais claro pareceria desligado.
    dados: { etiqueta: misturar(papel, S.text.color, 0.1), etiquetaTexto: cinza, circulo: cinza, circuloTexto: papel },
    // Da altura toda, para acompanhar o canto da linha. Se a ideia central da pessoa some no fundo da linha, a barra leva a cor dela, mais escura ou mais clara, até aparecer.
    lista: emBloco ? { imagem: barra(avivar(S.root.bg, [base.lista.fundo], 3)) } : {},
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/grafite.js']);
__m['lib/quadro-por-estilo/corporativo.js'] = {};
(function(exports){
// Corporativo, no quadro. A marca é a dupla de azuis do mapa: o marinho da ideia central no cabeçalho em bloco e o azul-claro dos passos
// na coluna e nas linhas da Lista. O cartão fica branco, sem sombra, com o contorno dos passos; o da coluna recua.
const { ler, misturar } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, base }) => {
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá um bloco: aí vale a fórmula.
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const { on: comAzul, step: azulClaro, stepBd: contorno, stepFg: marinho } = S.types; // as cores dos passos no mapa
  const dados = misturar(S.text.muted, S.text.color, 0.18); // o cinza-azulado do mapa, mais firme: 6,2:1 no cartão. Mais que isso, o concluído deixa de recuar
  return {
    area: { texto: dados },
    coluna: { secundario: dados, ...(comAzul && { fundo: azulClaro, borda: misturar(azulClaro, contorno, 0.45) }) },
    // Sem `raio`, o bloco fica com o canto da ideia central (4): quase reto, lê-se como título da coluna, e não como mais um cartão.
    // É também o canto da coluna (13) menos o recuo (9).
    cabecalho: emBloco ? { fundo: S.root.bg, texto: S.root.fg, margem: 9 } : {},
    nome: { tamanho: base.nome.tamanho + 1 }, // 14 px, como o título do cartão; acompanha a letra e o tamanho que a pessoa puser
    cartao: comAzul ? { borda: contorno } : {},
    lista: comAzul ? { fundo: azulClaro, borda: contorno } : {}, // a linha é o passo do mapa
    dados: {
      fonte: 'inter', tamanho: 12.5, cor: dados, // a letra é estreita: em 12, a origem e as etiquetas, meio ponto menores, se apertam
      ...(comAzul && { etiqueta: azulClaro, etiquetaTexto: marinho }),
      ...(emBloco && { circulo: S.root.bg, circuloTexto: S.root.fg }), // dele sai também a cor do botão "Adicionar"
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/corporativo.js']);
__m['lib/quadro-por-estilo/editorial.js'] = {};
(function(exports){
// Editorial, no quadro. A marca é a manchete do mapa: o nome da coluna grande, sobre régua grossa. Todo o resto é tinta leve sobre papel:
// título de peso normal com o sublinhado fino, coluna da cor da página, sem sombra, e a Lista como tabela de jornal.
const { legivel, misturar, regua: reguaDaLista } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, base }) => {
  const papel = base.area.fundo;
  const tinta = base.titulo.cor;
  const regua = legivel(base.cabecalho.linha, [papel], 3); // a cor da linha do mapa, levada a aparecer no fundo que a pessoa puser
  // Se a pessoa deu fundo ou forma à ideia central, ela deixa de ser manchete; se trocou a caixa, o cartão é o dela. Aí vale a fórmula.
  const manchete = S.root.shape === 'none';
  const semCaixa = S.box.fill === 'underline';
  const grossa = manchete ? Math.min(4, base.cabecalho.espessura + 2) : base.cabecalho.espessura; // 3 px, a régua da ideia central
  return {
    coluna: { fundo: papel, borda: misturar(papel, tinta, 0.1) },
    ...(manchete && {
      cabecalho: { linha: regua, espessura: grossa, ponta: 'none' },
      // 18 px: o nome da fórmula e mais um tanto do título, para a manchete seguir a letra e o tamanho que a pessoa puser. Até 22 cabe na coluna.
      nome: { tamanho: Math.max(base.nome.tamanho, Math.min(22, base.nome.tamanho + base.titulo.tamanho * 0.28)) },
    }),
    titulo: { tamanho: base.titulo.tamanho + 0.5, peso: S.text.weight, altura: 22 / 15 }, // 15 px em linhas de 22: no pixel inteiro
    dados: { tamanho: base.dados.tamanho + 0.5, etiquetaTexto: misturar(papel, tinta, 0.8) }, // 12 px, e a etiqueta em tinta: cinza sobre cinza se apagava
    ...(semCaixa && {
      cartao: { espessura: 1, borda: misturar(papel, tinta, 0.155), sombra: 'none' },
      sinal: { ...base.sinal, previa: { imagem: `linear-gradient(${regua} 0 0) center 78%/calc(100% - 6px) 1px no-repeat` } },
    }),
    lista: {
      regua: reguaDaLista(regua, grossa), // embaixo dos nomes das colunas, a mesma do cabeçalho do quadro
      // Sem caixa, com a régua do começo ao fim do texto (o recuo da linha é 14 de cada lado) e 4 px acima do pé, para não encostar no contorno
      // que o mouse acende. É mais leve que a do cartão, porque atravessa a tela inteira; nunca abaixo de 3:1.
      ...(semCaixa && { fundo: papel, borda: papel, imagem: `linear-gradient(${legivel(misturar(papel, regua, 0.45), [papel], 3)} 0 0) center bottom 4px/calc(100% - 28px) 1px no-repeat` }),
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/editorial.js']);
__m['lib/quadro-por-estilo/blueprint.js'] = {};
(function(exports){
// Blueprint, no quadro. A marca é o desenho técnico do mapa: a ideia central em bloco branco no cabeçalho e a linha que sai da borda da
// coluna e chega em cada cartão com uma bolinha, também na Lista. O resto é um papel só: o cartão tem a cor da folha, e só o traço branco o desenha.
const { claridade, comAlfa, contraste, ler, legivel, misturar, sobre } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, base }) => {
  const papel = base.area.fundo;
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá um bloco: aí vale a fórmula.
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;

  // Num papel claro (ajuste da pessoa), o texto branco do mapa some e o azul translúcido da caixa vira cinza: aí o azul fica cheio, com a letra
  // do mapa. A conta parte dela, e não da letra da base, que já vem escurecida para o cinza.
  const comCaixa = ['solid', 'balloon', 'outline'].includes(S.box.fill) && S.box.bgColor !== 'branch' && ler(S.box.bgColor)?.[3] > 0;
  const [naFolha, cheia] = [sobre(S.box.bgColor, papel), sobre(comAlfa(S.box.bgColor, 1), papel)];
  const naCheia = sobre(S.text.color, cheia);
  const encher = comCaixa && contraste(sobre(S.text.color, papel), papel) < 3 && contraste(naCheia, cheia) >= 4.5;
  const texto = encher ? naCheia : base.titulo.cor;
  const some = encher || contraste(texto, papel) < 3;
  const caixa = !comCaixa ? base.cartao.fundo : encher ? cheia : naFolha;

  // A caneta que risca a coluna: a cor do texto ou, onde ele some, a da caixa.
  const caneta = legivel(some ? caixa : texto, [papel], 3);
  const coluna = claridade(papel) < 0.6 ? misturar(papel, '#000000', 0.15) : base.coluna.fundo;
  const daLinha = base.cabecalho.linha; // a cor da linha do mapa
  const comBolinha = S.line.tip === 'dot'; // se a pessoa troca a ponta, a marca sai do cartão e da Lista
  const fio = contraste(daLinha, coluna) >= 3 ? daLinha : legivel(caneta, [coluna], 3);
  // O contorno da coluna fica entre a linha, que sai dele, e o papel. Em cima, onde a faixa o cobre, um fio igual por fora fecha a caixa.
  const contornoDaColuna = misturar(papel, caneta, 0.5);

  // Da borda da coluna (8 px antes do cartão) ao meio do contorno dele, na altura da primeira linha do título. Em `depois`, porque é essa
  // camada que a base enfraquece no cartão concluído.
  const contorno = base.cartao.espessura;
  const chegada = 8 + contorno / 2;
  const altura = Math.round(11 - contorno + (base.titulo.tamanho * base.titulo.altura) / 2 - 2.5);
  const ligacao = {
    depois: {
      margem: `${altura}px auto auto ${-8 - contorno}px`, largura: `${chegada + 2.5}px`, altura: '5px', naFrente: true,
      fundo: `radial-gradient(circle at ${chegada}px 50%,${fio} 2.4px,transparent 2.6px),linear-gradient(${fio},${fio}) 0 2px/8px 1px no-repeat`,
    },
  };

  // Na Lista não há vão entre a coluna e o cartão: a mesma linha entra pela borda e para antes do título. No computador, no meio da linha
  // de altura fixa; no celular, onde o título quebra, na altura da primeira linha dele (10 px de respiro e letra de 15 px ou mais).
  // O centro da bolinha, em meio pixel, dá cinco inteiros de lado: redonda também em tela comum.
  const naLista = legivel(daLinha, encher ? [cheia] : [caixa, base.lista.fundo], 3);
  const primeiraLinha = Math.round(10 + (Math.max(15, base.titulo.tamanho) * base.titulo.altura) / 2 - 2.5);
  const lugar = (largura) => `0 min(50% + .5px,${primeiraLinha}px)/${largura}px 5px no-repeat`;
  const entrada = `radial-gradient(circle at 5.5px 50%,${naLista} 2.4px,transparent 2.6px) ${lugar(8)},linear-gradient(transparent 2px,${naLista} 2px 3px,transparent 3px) ${lugar(5)}`;

  // A malha do mapa, com as linhas em pé 15 px para a esquerda: nas de fábrica, as fortes encostariam na borda das colunas.
  const forte = S.bg.patternColor;
  const fina = 'rgba(255,255,255,.05)';
  const emPe = (cor, x) => `linear-gradient(90deg,transparent ${x}px,${cor} ${x}px ${x + 1}px,transparent ${x + 1}px)`;
  const deitada = (cor) => `linear-gradient(${cor} 1px,transparent 1px)`;
  const malha = [deitada(forte), emPe(forte, 85), deitada(fina), emPe(fina, 5)].join();

  return {
    ...(S.bg.pattern === 'blueprint' && { area: { padrao: malha } }), // na ordem e no tamanho das quatro camadas do mapa
    // "+ Adicionar cartão" um tom mais claro que o da fórmula: lê também na coluna acesa, que recebe o cartão arrastado.
    coluna: { fundo: coluna, borda: contornoDaColuna, sombra: `0 -1px 0 0 ${contornoDaColuna}`, ...(!some && { secundario: misturar(coluna, texto, 0.67) }) },
    // Canto 9, o dos cartões logo embaixo: reto, como no mapa, pareceria peça de outro jogo. Maior, se a pessoa arredondar a ideia central.
    cabecalho: emBloco ? { fundo: S.root.bg, texto: S.root.fg, margem: 9, raio: Math.max(9, base.cabecalho.raio) } : {},
    nome: { tamanho: base.nome.tamanho + 1 }, // 13,5 px, acima do título; acompanha a letra e o tamanho que a pessoa puser
    // Com o mouse, a fórmula escurece pouco: na folha azul basta, com a sombra; no papel claro, a sombra some, e o passo é maior.
    cartao: comCaixa ? { fundo: caixa, ...(encher && { fundoMouse: misturar(caixa, contraste(texto, '#000000') > contraste(texto, '#ffffff') ? '#000000' : '#ffffff', 0.2) }) } : {},
    titulo: { peso: S.text.weight, ...(encher && { cor: texto }) },
    // O círculo um passo atrás do branco, que é do bloco, do título e do botão "Adicionar".
    dados: { fonte: 'jet', cor: misturar(caixa, texto, 0.74), etiquetaTexto: misturar(caixa, texto, 0.88), circulo: misturar(caixa, texto, 0.8), circuloTexto: caixa, botao: caneta, botaoTexto: some ? texto : caixa },
    // Na Lista, onze contornos inteiros chamariam mais que os títulos. No papel claro, a linha tem o azul cheio do cartão.
    lista: {
      ...(comCaixa && { borda: misturar(caixa, base.cartao.borda, 0.5), ...(encher && { fundo: caixa }) }),
      ...(comBolinha && { imagem: entrada }),
    },
    ...(comBolinha && { sinal: { ...base.sinal, ...ligacao } }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/blueprint.js']);
__m['lib/quadro-por-estilo/tinta.js'] = {};
(function(exports){
// Livro, no quadro. A marca é a cabeça de página: o nome da coluna em maiúsculas pequenas sobre régua dupla, como a ideia de destaque do mapa.
// O resto é um papel só, texto leve e uma letra só, e a Lista é um sumário de linhas pontilhadas.
const { legivel, misturar, sublinhado } = __m['lib/quadro-por-estilo/pecas.js'];

// Em letra de mão ou de cartaz, só maiúsculas não se leem.
const SEM_MAIUSCULAS = ['caveat', 'quill', 'kalam', 'patrick', 'marker', 'amatic', 'bangers'];

const receita = ({ S, cor, base }) => {
  const papel = base.area.fundo;
  const semCaixa = S.box.fill === 'underline';
  const folha = semCaixa ? papel : base.cartao.fundo; // o fundo do cartão
  const tinta = legivel(base.titulo.cor, [folha], 4.5);
  const regua = legivel(base.cabecalho.linha, [base.coluna.fundo, papel], 3); // a cor da linha do mapa, levada a aparecer no fundo que a pessoa puser
  const e = base.cabecalho.espessura;
  // Se a pessoa deu fundo ou forma à ideia central, ela deixa de ser cabeça de página; se trocou a caixa, o cartão é o dela. Aí vale a fórmula.
  const cabeca = S.root.shape === 'none';
  // A linha sob o título é a que o mapa põe sob a ideia: na cor do texto ou, com uma cor por galho, na do galho.
  const porGalho = S.line.mode === 'branch';
  const linha = legivel(porGalho ? cor : tinta, [papel], 3);
  const pontos = legivel(misturar(papel, regua, 0.6), [papel], 3);
  // a textura do papel também dentro da linha da Lista: a linha lisa a deixava em tiras, só nos vãos e nas margens
  const grao = S.bg.pattern === 'paper' ? `,radial-gradient(${S.bg.patternColor} .6px,transparent .8px) 0 0/7px 7px,radial-gradient(${S.bg.patternColor} .5px,transparent .7px) 0 0/11px 11px` : '';
  return {
    coluna: { padrao: 'none' }, // a textura fica no fundo da tela: nos vãos de 8 px ela parecia sujeira
    ...(cabeca && {
      // a segunda régua, 2 px acima da divisória e da mesma grossura; no traço tracejado, uma só
      cabecalho: { linha: regua, ...(!S.line.dash && { sinal: { imagem: `linear-gradient(${regua} 0 0) center bottom ${e + 2}px/calc(100% - 2*var(--q-margem)) ${e}px no-repeat` } }) },
      ...(!SEM_MAIUSCULAS.includes(base.nome.fonte) && { nome: { tamanho: Math.max(12, base.nome.tamanho * 0.9), caixa: 'uppercase', espaco: '.08em' } }), // 12,5 px
    }),
    titulo: { tamanho: base.titulo.tamanho + 0.5, peso: S.text.weight, altura: 22 / 15 }, // 15 px em linhas de 22: no pixel inteiro
    dados: {
      fonte: S.text.font === 'lora' ? 'lora' : 'serif', tamanho: 12, // a letra de livro, como na pílula do mapa; menor que 12 ela some
      etiquetaTexto: misturar(folha, tinta, 0.82), // a menor letra do cartão: mais escura que o prazo, mais clara que o título
      circulo: legivel(misturar(folha, tinta, 0.75), [folha], 5.2), circuloTexto: folha, // na tinta cheia, era a mancha mais escura do cartão; os 5,2 guardam a letra clara em texto de cor
    },
    ...(semCaixa && {
      // Contorno leve, para a linha do título ser o traço mais forte; em fundo preto a mistura sumia, e aí ele clareia. A borda que a pessoa põe na
      // caixa engrossa essa linha, como no mapa. O 1,25, que a tela mostra como 1, diz à base que o contorno fica: com 1 fixo, ela o tirava.
      cartao: { fundo: papel, borda: legivel(misturar(papel, tinta, 0.16), [papel], 1.3), espessura: S.box.border ? 1.25 : 1, sombra: 'none' },
      // Pontos de 1 px do começo ao fim do texto (o recuo da linha é 14 de cada lado), 4 px acima do pé, para não encostar no contorno do mouse.
      lista: { fundo: papel, borda: papel, imagem: `repeating-linear-gradient(90deg,${pontos} 0 1px,transparent 1px 4px) center bottom 4px/calc(100% - 28px) 1px no-repeat${grao}` },
      // Na prévia não há régua no cabeçalho: é a linha do cartãozinho, no pé e solta do título, que mostra a cor da linha do mapa.
      sinal: { ...sublinhado(linha, Math.max(1, Math.min(3, S.box.border))), previa: { imagem: `linear-gradient(${porGalho ? linha : regua} 0 0) center bottom/calc(100% - 6px) 1px no-repeat` } },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/tinta.js']);
__m['lib/quadro-por-estilo/pena.js'] = {};
(function(exports){
// Papel e pena, no quadro. A marca é o traço de pena do mapa, que sai firme e termina num fio: embaixo do nome da coluna e de cada linha da
// Lista. O lacre de cera, a única cor do mapa além da tinta, é o círculo do responsável. O resto é papel de carta, sem textura no cartão.
const { claridade, legivel, misturar } = __m['lib/quadro-por-estilo/pecas.js'];

// `nota` são as escolhas da pessoa que não mudam o desenho, mas também não podem tirá-lo: a base refaz o que está igual ao de fábrica, e a nota
// o faz diferente. Sem ela, trocar só a paleta deixaria a coluna sem linha nenhuma, e trocar só a cor da linha traria a textura ao cartão.
const svg = (caixa, nota, miolo, ajuste = 'none') => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${caixa}" preserveAspectRatio="${ajuste}"><desc>${nota}</desc>${miolo}</svg>`)}")`;
// Traços cheios, numa folha de 100 por 10: a peça `desenho` tem a mesma espessura do começo ao fim, e pena não.
const DO_NOME = 'M0 6C12 3.8 30 4.2 52 5.8C70 6.9 86 7.4 100 7.2V8.7C86 9 70 9 52 8.8C30 8.4 12 9 0 10Z';
const DA_LISTA = 'M0 .6C22 1 50 5.2 100 7.2V10H0Z';

const receita = ({ S, base, n }) => {
  const papel = base.area.fundo;
  const lacre = S.palette[1];
  const tinta = legivel(base.cabecalho.linha, [base.coluna.fundo, papel], 3); // a cor da linha do mapa, levada a aparecer no fundo que a pessoa puser
  // Vale enquanto a linha do mapa é a de pena e contínua, e a ideia central não tem forma. Se a pessoa mudou isso, a linha é a da fórmula.
  const comPena = S.line.shape === 'quill' && !S.line.dash && S.root.shape === 'none';
  const semCaixa = S.box.fill === 'none'; // se a pessoa deu caixa às ideias, o cartão e a Lista são os dela
  const claro = claridade(papel) > 0.6;
  const folha = (branco, toque = 0.01) => misturar(misturar(papel, '#ffffff', branco), base.titulo.cor, toque); // o toque de tinta, que não se vê, mantém a folha quando só a cor do texto muda
  const daLista = legivel(misturar(papel, tinta, 0.45), [papel], 2); // mais claro que o título, que tem letra fina: o traço só separa as linhas
  // a textura do papel também dentro da linha da Lista: a linha lisa a deixava em tiras, só nos vãos e nas margens
  const grao = S.bg.pattern === 'paper' ? `,radial-gradient(${S.bg.patternColor} .6px,transparent .8px) 0 0/7px 7px,radial-gradient(${S.bg.patternColor} .5px,transparent .7px) 0 0/11px 11px` : '';
  const alto = Math.min(9, Math.max(5, S.line.width * 2.5)); // a altura do traço do nome: 6 px, e mais se a pessoa engrossar a linha
  // O acento da maiúscula sobe acima da linha: com menos que isto, o da quarta linha do título aparece embaixo da terceira. Em px inteiros, com folga para o arredondamento.
  const corpo = Math.round(base.titulo.tamanho * 2) / 2;
  const { imagem: _textura, ...semTextura } = base.sinal;
  return {
    coluna: { padrao: 'none' }, // a letra fina é cheia de pingos e cedilhas: pontos atrás dela sujam a leitura
    ...(comPena && {
      cabecalho: {
        espessura: S.line.width / 1000, // a régua da fórmula some e o traço toma o lugar dela; não é 0 para seguir a grossura que a pessoa puser
        // Folha do tamanho do traço na coluna aberta (262 px). A recolhida, de 26, mostra só o começo dele: espremido inteiro, virava um borrão.
        sinal: { imagem: `${svg(`262 ${alto}`, `${S.palette} ${S.root.bg}`, `<path transform="scale(2.62 ${alto / 10})" d="${DO_NOME}" fill="${tinta}"/>`, 'xMinYMax slice')} center bottom/calc(100% - 2*var(--q-margem)) ${alto}px no-repeat` },
      },
    }),
    titulo: { altura: S.text.font === 'quill' ? Math.min(2.2, (Math.ceil(corpo * 2.13) + 0.01) / corpo) : base.titulo.altura },
    nome: { tamanho: Math.max(base.nome.tamanho, Math.min(16, base.nome.tamanho * 1.07)) }, // 16 px; mais que isso, o pé do "f" encosta no traço
    dados: {
      fonte: 'lora', tamanho: 12, circulo: lacre, botao: tinta,
      etiquetaTexto: misturar(semCaixa ? papel : base.cartao.fundo, base.titulo.cor, 0.84), // a menor letra do cartão: mais escura que o prazo, mais clara que o título
    },
    sinal: semTextura,
    ...(semCaixa && {
      ...(claro && { cartao: { fundo: folha(0.41), fundoMouse: folha(0.7) } }),
      // Sem caixa: o traço vai do começo ao fim do texto (o recuo da linha é 14 de cada lado) e clareia no fim; 2 px acima do pé, para não encostar
      // no contorno que o mouse acende.
      lista: {
        fundo: claro ? folha(0.015, 0.005) : papel, borda: papel, // a cor do papel, com o toque de tinta
        imagem: `${svg('100 10', '', `<linearGradient id="t"><stop offset=".35" stop-color="${daLista}"/><stop offset="1" stop-color="${daLista}" stop-opacity=".3"/></linearGradient><path d="${DA_LISTA}" fill="url(#t)"/>`)} center bottom 2px/calc(100% - 28px) 2px no-repeat${grao}`,
      },
      // Na prévia, o lacre só nos cartões da coluna do meio: em todos, parecia aviso de coisa por ler. Nas outras vai a folha vazia, só com a nota:
      // sem ela, ao trocar a linha ou a paleta, a textura voltava aos cartões dessas colunas e não aos da do meio.
      sinal: { previa: { imagem: `${svg('4 4', `${S.line.color} ${S.palette}`, lacre && n === 1 ? `<circle cx="2" cy="2" r="1.9" fill="${lacre}"/>` : '')} right 3px bottom 2px/4px 4px no-repeat` } },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/pena.js']);
__m['lib/quadro-por-estilo/rabisco.js'] = {};
(function(exports){
// Rabisco, no quadro. A marca é a caneta que vai e volta: o rabisco vermelho-alaranjado da ideia central embaixo do nome da coluna, e o
// contorno de duas voltas do mapa, na cor do galho, no cartão e na Lista. O resto é papel liso.
const { claridade, comAlfa, contraste, legivel, matiz, misturar, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

// Traços de caneta numa folha de `l` por `a`, que estica com o lugar sem engrossar a linha. `partes`: [caminho, grossura, opacidade].
// `nota` são as escolhas da pessoa que não mudam o desenho, mas também não podem tirá-lo: a base refaz o que está igual ao de fábrica.
const caneta = (partes, cor, nota, onde, [l, a] = [100, 100], [vx, vy] = [1, 1]) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${l} ${a}" preserveAspectRatio="none"><desc>${nota}</desc><g fill="none" stroke="${cor}" stroke-linecap="round" stroke-linejoin="round" transform="matrix(${vx} 0 0 ${vy} ${vx < 0 ? l : 0} ${vy < 0 ? a : 0})">${partes.map(([d, px, op = 1]) => `<path d="${d}" stroke-width="${px}" stroke-opacity="${op}" vector-effect="non-scaling-stroke"/>`).join('')}</g></svg>`,
)}") ${onde} no-repeat`;

// Ida e volta sem levantar a caneta. Três, para que colunas vizinhas não tenham o mesmo rabisco.
const VAIVEM = [
  'M1 34C22 4 60 30 98.8 8C74 52 38 36 6 68C30 48 56 88 80 78',
  'M1 12C30 36 64 0 98.8 24C70 40 44 60 12 58C38 76 66 56 91 88',
  'M1 30C28 2 56 24 98.8 14C76 56 42 40 8 72C30 54 48 86 69 80',
];

// Uma volta da caneta em cada lado: a que distância da beira ela começa e acaba, em px (de cima para baixo, da esquerda para a direita), e
// quanto balança no caminho. O quinto número é a ponta: a volta chega ali pelo canto, passa do começo e sobra solta.
const NO_CARTAO = [
  { alto: [2.2, 2, -1, 1], baixo: [1.8, 2, 1.2, -0.8], esquerda: [3.2, 3.2, -0.6, 0.4], direita: [3.2, 3.2, 0.5, -0.8] },
  { alto: [0.9, 2.8, -0.3, -1.8, 3.8], baixo: [3.4, 2.6, -2.6, -1.2], esquerda: [5.6, 5, 0.2, -0.6], direita: [5.8, 5, -0.4, -0.6] },
];
// Na linha da Lista, a segunda volta sai de dentro, cruza a primeira no meio do alto e acaba por fora; embaixo, o contrário.
const NA_LISTA = [
  { alto: [1.6, 1.6, -0.4, 0.4], baixo: [1.6, 1.6, 0.4, -0.4], esquerda: [1.4, 1.4], direita: [1.4, 1.4] },
  { alto: [4.4, 1, -0.8, -0.2], baixo: [1, 4, -0.2, -1], esquerda: [3.6, 3.6], direita: [3.4, 3.4] },
];

// As duas voltas em oito partes: os cantos, de `l` por `a` px, têm o mesmo tamanho em qualquer altura, e só os lados esticam entre eles.
const contorno = (voltas, [l, a], cor, nota, px, [fina, clara]) => {
  const canto = (x, y) => `M${x} ${a}C${x} ${a * 0.36} ${x + (l - x) / 3} ${y} ${l} ${y}`;
  const deitado = ([de, ate, m, n, ponta]) => `M${ponta ? 1 : 0} ${de}C34 ${de + m} 66 ${ate + n} 100 ${ate}${ponta ? `M0 ${ponta}L8 ${ponta + 0.8}` : ''}`;
  const dePe = ([de, ate, m = 0, n = 0]) => `M${de} 0C${de + m} 34 ${ate + n} 66 ${ate} 100`;
  const [largo, comprido] = [`calc(100% - ${2 * l}px)`, `calc(100% - ${2 * a}px)`];
  return [
    [(v) => canto(v.esquerda[0], v.alto[4] ?? v.alto[0]), `0 0/${l}px ${a}px`, [l, a], [1, 1]],
    [(v) => canto(v.direita[0], v.alto[1]), `100% 0/${l}px ${a}px`, [l, a], [-1, 1]],
    [(v) => canto(v.direita[1], v.baixo[1]), `100% 100%/${l}px ${a}px`, [l, a], [-1, -1]],
    [(v) => canto(v.esquerda[1], v.baixo[0]), `0 100%/${l}px ${a}px`, [l, a], [1, -1]],
    [(v) => deitado(v.alto), `${l}px 0/${largo} ${a}px`, [100, a], [1, 1]],
    [(v) => deitado(v.baixo), `${l}px 100%/${largo} ${a}px`, [100, a], [1, -1]],
    [(v) => dePe(v.esquerda), `0 ${a}px/${l}px ${comprido}`, [l, 100], [1, 1]],
    [(v) => dePe(v.direita), `100% ${a}px/${l}px ${comprido}`, [l, 100], [-1, 1]],
  ].map(([parte, onde, folha, virada]) => caneta([[parte(voltas[0]), px], [parte(voltas[1]), px * fina, clara]], cor, nota, onde, folha, virada)).join(',');
};

const azul = (c) => !!c && viveza(c) > 0.04 && matiz(c) > 210 && matiz(c) < 290;

const receita = ({ S, base, cor, n }) => {
  // Dos dois azuis da paleta, o vivo vai para a faixa azul e o marinho para a cinza: a fórmula os dá ao contrário. Só enquanto os dois são azuis.
  const [ceu, marinho] = [S.palette[0], S.palette[6]];
  const doisAzuis = azul(ceu) && azul(marinho) && claridade(ceu) > claridade(marinho);
  const trocado = doisAzuis && cor === marinho ? ceu : doisAzuis && cor === ceu ? marinho : cor;
  // O marinho cheio pesaria mais que as outras colunas e se confundiria com o anel do foco: no cartão claro, a cor escura do galho clareia.
  const papel = base.cartao.fundo;
  const daColuna = claridade(trocado) < claridade(papel) && contraste(trocado, papel) > 5 ? misturar(trocado, papel, 0.25) : trocado;
  const tinta = S.box.borderColor === 'branch' ? daColuna : base.cartao.borda; // a cor de contorno que a pessoa escolheu
  const nota = `${S.family} ${S.palette} ${S.line.color} ${S.root.bg}`;
  // O mesmo para a borda da Lista, que não tem onde levar a nota: a cor do cartão com um fio de transparência que não se vê. Sem ela, trocar a
  // paleta ou a cor do contorno poria uma terceira linha em volta das duas voltas.
  const escolhas = [...S.palette, S.box.borderColor].reduce((t, c) => t + claridade(c) + viveza(c), 0);
  const semBorda = comAlfa(papel, 1 - escolhas / 1000);
  const px = S.box.border;
  const comVoltas = S.box.fill === 'doodle' && px > 0; // com outra caixa, o cartão e a Lista são os dela
  // 18 por 14 px no canto de fábrica; o que a pessoa escolhe abre ou fecha, até onde cabe no cartão de uma linha.
  const canto = [18, 14].map((v) => Math.round(Math.min(20, Math.max(9, (v * S.box.radius) / 14))));
  const sobra = Math.max(0, px / 2 - 1); // a caixa mais grossa cresce para fora, sem chegar no texto
  return {
    // O rabisco é o oval da ideia central; com outra forma, o mapa não tem o vermelho, e o cabeçalho é o da fórmula.
    ...(S.root.shape === 'circle' && {
      cabecalho: {
        espessura: -S.line.width, // fica 0: o rabisco toma o lugar da régua, também quando a pessoa engrossa a linha
        sinal: { imagem: caneta([[VAIVEM[n % 3], Math.min(2.4, Math.max(1.2, S.line.width / 1.3))]], legivel(S.ui.sel, [base.coluna.fundo], 3), nota, 'var(--q-margem) calc(100% - 1px)/66% 10px') },
      },
    }),
    nome: { tamanho: Math.max(base.nome.tamanho, Math.min(22, (base.nome.tamanho * 17) / 14)) }, // 17 px: maior que o título, como a ideia central
    dados: { fonte: 'patrick', tamanho: 13 },
    ...(comVoltas && {
      cartao: { espessura: -px, contorno: canto.map((v) => `${v}px`).join('/'), fundoMouse: misturar(papel, tinta, 0.05) }, // fica 0: o contorno é o desenho, na grossura da caixa
      sinal: {
        depois: { margem: `${-1 - sobra}px ${-3 - sobra}px`, alterna: true, fundo: contorno(NO_CARTAO, canto, tinta, nota, px, [0.6, 0.6]) },
        previa: { sombra: `0 0 0 1px ${tinta}` },
      },
      lista: { borda: semBorda, imagem: contorno(NA_LISTA, [Math.min(18, canto[0]), Math.min(12, canto[1])], tinta, nota, Math.min(3, px * 0.7), [0.7, 0.5]) },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/rabisco.js']);
__m['lib/quadro-por-estilo/sketchnote.js'] = {};
(function(exports){
// Sketchnote, no quadro. A marca é a cor cheia com o contorno preto da caneta fora do lugar: nos cartões, na cor do galho, e no
// cabeçalho, que é o balão rosa da ideia central. Tudo em maiúsculas estreitas, como no mapa, sobre papel claro.
const { claridade, comAlfa, contraste, ler, misturar, tom } = __m['lib/quadro-por-estilo/pecas.js'];

// Um traço de caneta numa folha de `l` por `a`, que estica com o lugar sem engrossar. `nota` é uma escolha da pessoa que não muda o desenho,
// mas também não pode tirá-lo: a base refaz o sinal do cabeçalho quando a cor da ideia central muda e ele não.
const caneta = (d, cor, px, { onde = '0 0/100% 100%', folha: [l, a] = [100, 100], vira: [x, y] = [1, 1], nota = '' } = {}) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${l} ${a}" preserveAspectRatio="none"><desc>${nota}</desc><path d="${d}" transform="matrix(${x} 0 0 ${y} ${x < 0 ? l : 0} ${y < 0 ? a : 0})" fill="none" stroke="${cor}" stroke-width="${px}" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>`,
)}") ${onde} no-repeat`;

// O contorno em volta da caixa: `x` e `y` são onde o canto acaba. A ponta do traço passa do começo e deita para dentro, como no mapa.
const caixa = (x, y) => `M${x + 1} 3.4C${x * 0.7} 3 1.3 ${y * 0.36} 1.1 ${y}C.7 38 1.4 64 1 ${100 - y}C1 ${100 - y * 0.4} ${x * 0.36} 98.2 ${x} 98.2C34 99 64 97.4 ${100 - x} 98.2C${100 - x * 0.4} 98.2 99 ${100 - y * 0.4} 99 ${100 - y}C99.4 64 98.7 38 99.1 ${y}C99.2 ${y * 0.36} ${100 - x * 0.32} 1.8 ${100 - x} 1.8C67 2.6 34 1 ${x - 0.5} 1.6`;
// O balão da ideia central, achatado na altura do cabeçalho.
const BALAO = 'M8.5 2.2C36 1 66 2.6 92 1.8C97 2 99.2 20 99 49C98.8 80 96.6 97.6 91.4 98C64 97 34 99 7.6 98C3 97.4 .9 80 1 50C1.1 20 3.4 3.4 10 3.6';
// Para baixo e para a direita da cor. No cabeçalho desce menos: o balão não encosta no primeiro cartão.
const NO_CARTAO = '1px -4px -4px 0px';
const NO_CABECALHO = '1px -4px -2px 0px';

// Na Lista, o mesmo desencontro por dentro da linha. O contorno vem em oito partes, para o canto de `l` px não esticar com a largura.
const contornoDaLinha = (cor, px, l) => {
  const meio = `calc(100% - ${2 * l}px)`;
  return [
    ['M3.4 10C3.4 5.6 5 4 10 3.8', `0 0/${l}px ${l}px`, [10, 10]],
    ['M1.2 10C1.2 5 3 3.2 10 3', `100% 0/${l}px ${l}px`, [10, 10], [-1, 1]],
    ['M1.4 10C1.4 4 3 1.6 10 1.4', `100% 100%/${l}px ${l}px`, [10, 10], [-1, -1]],
    ['M3.2 10C3.2 4 5 1.4 10 1.2', `0 100%/${l}px ${l}px`, [10, 10], [1, -1]],
    ['M0 3.8C30 2.6 66 4.2 100 3', `${l}px 0/${meio} ${l}px`, [100, 10]],
    ['M0 1.2C34 2.4 64 1 100 1.4', `${l}px 100%/${meio} ${l}px`, [100, 10], [1, -1]],
    ['M3.4 0C3 34 3.6 66 3.2 100', `0 ${l}px/${l}px ${meio}`, [10, 100]],
    ['M1.2 0C1.6 34 1 66 1.4 100', `100% ${l}px/${l}px ${meio}`, [10, 100], [-1, 1]],
  ].map(([d, onde, folha, vira]) => caneta(d, cor, px, { onde, folha, vira })).join(',');
};
// A cor da linha para 4 px antes da direita e de baixo, com os quatro cantos redondos. Ela deixa passar parte da página, porque é por aí
// que o mouse aparece na linha; a tinta sai mais forte na mesma medida, e o que se vê é `cor`.
const PASSA = 0.45;
const corDaLinha = (cor, pagina, raio) => {
  const [c, f] = [ler(cor), ler(pagina)];
  const tinta = [0, 1, 2].map((i) => Math.round(255 * Math.min(1, Math.max(0, (c[i] - f[i] * PASSA) / (1 - PASSA)))).toString(16).padStart(2, '0')).join('');
  return `url("data:image/svg+xml,${encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%"><rect width="100%" height="100%" rx="${raio}" fill="#${tinta}" fill-opacity="${1 - PASSA}"/></svg>`,
  )}") 0 0/calc(100% - 4px) calc(100% - 4px) no-repeat`;
};

const receita = ({ S, base, n }) => {
  const px = Math.min(3, Math.max(1, S.box.border));
  const tinta = base.cartao.borda; // a cor de contorno que a pessoa escolheu, a preta de fábrica
  const pagina = base.area.fundo;
  const letraEscura = claridade(S.text.color) < 0.6;
  let cor = base.cartao.fundo;
  // Com letra clara, a cor escurece até a letra que a pessoa escolheu se ler sobre ela, em todas as colunas.
  for (let i = 0; !letraEscura && i < 60 && contraste(S.text.color, cor) < 6; i++) cor = tom(cor, -0.01);

  // Sem forma, em círculo ou sem cor, a ideia central não dá um balão: o cabeçalho é o da fórmula.
  const comBalao = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const oval = S.root.shape === 'oval'; // só o balão tem o contorno solto; em caixa ou pílula, a ideia central é lisa no mapa
  const desenhado = S.box.fill === 'sketch'; // com outra caixa, o cartão e a Lista são os dela
  const raio = Math.min(22, Math.max(9, S.box.radius));
  const k = raio / 9;
  const canto = Math.min(12, raio);
  // Enquanto a letra do estilo não carrega, vale a reserva do aparelho, mais alta: em maiúsculas, com menos de 1,3 a quarta linha do título passa
  // do corte. Em px inteiros, para a altura do cartão não cortar o pé do contorno.
  const corpo = Math.round(base.titulo.tamanho * 2) / 2;
  const linha = Math.ceil(corpo * Math.max(1.3, base.titulo.altura));
  const folha = letraEscura ? misturar(pagina, '#ffffff', 0.85) : pagina; // na Lista, a cor do cartão mais suave
  // A letra que só se lê na cor, e não na página, pede a linha cheia: ali o contorno anda por dentro dela.
  const soNaCor = contraste(S.text.color, pagina) < 4.5;

  const naLinha = misturar(folha, cor, 0.7); // a cor que se vê na linha da Lista

  return {
    ...(claridade(pagina) > 0.6 && { coluna: { fundo: misturar(pagina, '#ffffff', 0.45) } }),
    ...(comBalao && {
      cabecalho: {
        fundo: S.root.bg, texto: S.root.fg, margem: 9,
        // A emenda troca de lado de uma coluna para a outra.
        ...(oval && { sinal: { depois: { margem: NO_CABECALHO, fundo: caneta(BALAO, S.box.borderColor === 'branch' ? S.root.fg : tinta, px, { vira: [n % 2 ? -1 : 1, 1], nota: S.root.bg }) } } }),
      },
    }),
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 23) / 21) }, // a ideia central manda: 23 px, contra os 21 do título
    titulo: S.text.caps ? { caixa: 'uppercase', espaco: '.02em', altura: linha / corpo } : {},
    dados: {
      fonte: 'patrick', tamanho: 13, // a letra das tags e do autor na ideia central
      ...(desenhado && { cor: misturar(misturar(S.text.muted, S.text.color, 0.75), cor, 0.1) }),
      ...(desenhado && letraEscura && { etiqueta: comAlfa(misturar(cor, '#ffffff', 0.94), 0.58) }), // papel colado
    },
    ...(desenhado && {
      cartao: { ...(!letraEscura && { fundo: cor }), fundoMouse: letraEscura ? misturar(cor, '#ffffff', 0.18) : misturar(cor, '#000000', 0.15) },
      lista: {
        fundo: soNaCor ? cor : pagina, borda: soNaCor ? cor : pagina,
        imagem: [contornoDaLinha(tinta, Math.min(2, px * 0.8), canto + 1), !soNaCor && corDaLinha(naLinha, pagina, canto - 1)].filter(Boolean).join(','),
        ...(!soNaCor && { tinta: naLinha }), // para a base medir os dados e a bolinha contra ela, e não contra a página
      },
      sinal: {
        depois: { margem: NO_CARTAO, alterna: true, fundo: caneta(caixa(2 + 3 * k, 2 + 10 * k), tinta, px) },
        folga: [3, 3],
        tintas: [cor],
        previa: { sombra: `1.5px 1.5px 0 -.5px ${cor},1.5px 1.5px 0 .5px ${tinta}` },
      },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/sketchnote.js']);
__m['lib/quadro-por-estilo/caderno.js'] = {};
(function(exports){
// Caderno, no quadro. A marca são as duas canetas do mapa: o marca-texto cheio atrás de cada linha do título e o canto azul-escuro que abraça
// o nome da coluna, como abraça a ideia central. O resto é a folha: colunas na cor do papel, com contornos na cor da pauta.
const { claridade, comAlfa, contraste, legivel, matiz, misturar, sobre, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

// Um desenho cheio, numa folha de `l` por `a`, que estica com o lugar. `nota` são as escolhas da pessoa que não mudam o desenho, mas também
// não podem tirá-lo: a base refaz o que está igual ao de fábrica, e faria isso só nas colunas em que a cor não mudou.
const tracado = (l, a, d, cor, nota) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${l} ${a}" preserveAspectRatio="none"><desc>${nota}</desc><path d="${d}" fill="${cor}"/></svg>`,
)}") 0 0/100% 100% no-repeat`;

// O canto de caneta: desce fino pela esquerda, dobra, engrossa embaixo e sobe afinando à direita.
const DESCIDA = 'M0 0L.6 0C.8 40 1.6 74 4.6 89.4L8 89.4L8 98.8L5.2 98.8C1.4 80 .2 42 0 0Z';
const PUXADA = 'M0 4.4C30 4.6 72 4 100 .4C84 4.4 52 7.4 0 7.6Z';
// A passada do marca-texto, com as pontas e as beiras levemente tortas. Mais que isso, em linha curta viraria rabisco.
const PASSADA = 'M.5 19C32 15.5 68 18 99.3 14.5L100 87C70 90.5 34 88 0 91.5Z';

const DE_MAO = ['caveat', 'kalam', 'patrick', 'amatic', 'marker', 'quill'];
const semCor = (c) => viveza(c) < 0.04;
const graus = (a, b) => { const d = Math.abs(matiz(a) - matiz(b)); return Math.min(d, 360 - d); };

// A cor do marca-texto. Faixa de cor: a que a base casou com ela. Faixa cinza: o amarelo, primeiro galho do mapa, enquanto nenhuma outra
// faixa o pede; senão o pêssego, mais claro, porque cheio ele pesa e se confunde com o laranja da prioridade. As duas só trocam de lugar
// entre si, e por isso nenhuma se repete. Se a pessoa mudou uma delas na paleta, vale a escolha da base.
const daMarca = ({ S, cor, faixa, faixas }, papel) => {
  if (!faixa || !semCor(faixa)) return cor;
  const paleta = S.palette.map((c) => sobre(c, papel));
  const [amarelo, , , , pessego] = paleta;
  if (!pessego || Math.abs(matiz(pessego) - 60) > 15 || claridade(pessego) < 0.85) return cor;
  const outras = paleta.filter((c) => c !== amarelo && c !== pessego);
  const livre = Math.abs(matiz(amarelo) - 100) < 15 && !semCor(amarelo) && faixas.every((f) => semCor(f) || outras.some((o) => graus(f, o) < graus(f, amarelo)));
  const escolhida = !livre ? cor : cor === pessego ? amarelo : cor === amarelo ? pessego : cor;
  return escolhida === pessego ? misturar(pessego, '#ffffff', 0.3) : escolhida;
};

const receita = (contexto) => {
  const { S, base } = contexto;
  const nota = [S.family, S.palette, S.line.color, S.root.bg].join(' ');
  // A mesma nota para as cores, que não têm onde levá-la: um fio de transparência, sempre abaixo de 1%, que não se vê.
  const fio = 1 - [...nota].reduce((t, c) => (t * 31 + c.charCodeAt(0)) % 997, 0) / 100000;
  const comNota = (cor) => comAlfa(cor, fio);

  const papel = base.area.fundo;
  const claro = claridade(papel) > 0.6;
  const pauta = sobre(S.bg.patternColor, papel);
  // Letra escura pede folha branca, também sobre o fundo escuro que a pessoa puser; com letra clara, o cartão é o da fórmula.
  const letraEscura = claridade(S.text.color) < 0.6;
  const folha = !letraEscura ? base.cartao.fundo : claro ? misturar(papel, '#ffffff', 0.9) : '#ffffff';
  const contorno = comNota(letraEscura ? pauta : misturar(folha, pauta, 0.35));

  // A marca cede na direção da folha até o título se ler sobre ela.
  // A tinta é a do mapa, e não a de `base`, que já vem corrigida para o cartão da fórmula: num fundo escuro, clara demais para a folha branca.
  const escrita = legivel(sobre(S.text.color, folha), [folha], 4.7);
  let marca = daMarca(contexto, papel);
  for (let i = 0; i < 40 && contraste(escrita, marca) < 4.7; i++) marca = misturar(marca, folha, 0.15);

  const comCanto = S.root.shape === 'none'; // com forma, a ideia central não tem o canto no mapa: o cabeçalho é o da fórmula
  // A cor da ideia central. Onde ela some no fundo que a pessoa puser, a caneta vira clara (ou escura), em vez de um cinza no limite da leitura.
  const daIdeia = sobre(S.root.fg, papel);
  const caneta = contraste(daIdeia, papel) >= 4.7 ? daIdeia : misturar(papel, claro ? '#000000' : '#ffffff', 0.88);
  const comMarca = S.box.fill === 'highlight'; // com outra caixa, o cartão e a Lista são os dela

  // Os dados são a mesma caneta, mais fraca, em letra de mão que se lê miúda. Se a pessoa troca a letra do mapa por uma de imprensa, a dos
  // dados volta a ser a da fórmula. A etiqueta é a tinta da pauta; em outra caixa, a da fórmula.
  const dados = {
    ...(DE_MAO.includes(S.text.font) && { fonte: 'patrick', tamanho: 13 }),
    cor: misturar(escrita, comMarca ? folha : base.cartao.fundo, 0.25),
    ...(comMarca && { etiqueta: misturar(folha, pauta, claridade(folha) > 0.6 ? 0.4 : 0.2), etiquetaTexto: misturar(escrita, folha, 0.2) }),
  };

  // A Caveat é miúda: 22 px no nome e 20 no título, como no mapa. A altura cai em pixel inteiro, para as passadas terem o mesmo passo.
  const titulo = Math.min(28, (base.titulo.tamanho * 20) / 18);
  return {
    coluna: { fundo: papel, borda: claro ? misturar(pauta, S.text.color, 0.12) : misturar(papel, pauta, 0.45), ...(comCanto && { texto: caneta }) },
    ...(comCanto && {
      cabecalho: {
        texto: caneta,
        espessura: -S.line.width, // fica 0: o canto toma o lugar da régua, também quando a pessoa engrossa a linha
        sinal: {
          antes: { margem: '9px auto 0 9px', largura: '8px', fundo: tracado(8, 100, DESCIDA, caneta, nota) },
          depois: { margem: 'auto 9px 0 15px', altura: '8px', fundo: tracado(100, 8, PUXADA, caneta, nota) },
        },
      },
    }),
    ...(base.nome.fonte === 'caveat' && { nome: { tamanho: Math.min(28, (base.nome.tamanho * 22) / 18) } }),
    titulo: { ...(comMarca && { cor: escrita }), ...(S.text.font === 'caveat' && { tamanho: titulo, altura: Math.round(titulo * 1.25) / titulo }) },
    dados,
    ...(comMarca && {
      cartao: {
        fundo: comNota(folha), borda: contorno, espessura: Math.max(1, S.box.border), fundoMouse: comNota(misturar(folha, marca, 0.16)),
        ...(S.box.shadow === 'none' && { sombra: 'none' }), // tinta sobre papel, como no mapa; a sombra que a pessoa escolher aparece
      },
      lista: { borda: contorno },
      sinal: { marca: tracado(100, 100, PASSADA, marca, nota), tintas: [marca] },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/caderno.js']);
__m['lib/quadro-por-estilo/lousa.js'] = {};
(function(exports){
// Quadro negro, no quadro. A marca é o giz branco: a mancha macia que o apagador deixa no cartão, sem contorno, e o tracejado à mão das
// linhas do mapa embaixo do nome da coluna.
const { comAlfa, contraste, legivel, ler, misturar } = __m['lib/quadro-por-estilo/pecas.js'];

// `nota` são as escolhas da pessoa que não mudam o desenho, mas também não podem tirá-lo: a base tira o que ficou igual ao de fábrica.
const svg = (l, a, miolo, nota) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${l}" height="${a}" viewBox="0 0 ${l} ${a}" preserveAspectRatio="none"><desc>${nota}</desc>${miolo}</svg>`,
)}")`;

// O pó espalhado numa folha de `l` por `a`: largo, macio, sem ponto nem risco. Deitado, parece madeira; por isso `giro`.
const po = (l, a, { cor, forca, grao, giro, nota }) => {
  const [r, g, b] = ler(cor) || [1, 1, 1];
  return svg(l, a, `<filter id="p" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency="${grao}" numOctaves="3" seed="8"/><feColorMatrix values="0 0 0 0 ${r} 0 0 0 0 ${g} 0 0 0 0 ${b} ${forca} 0 0 0 ${-forca * 0.36}"/></filter><rect x="${-l / 2}" y="${-a / 2}" width="${l * 2}" height="${a * 2}" transform="rotate(${giro} ${l / 2} ${a / 2})" filter="url(#p)"/>`, nota);
};

// A linha das ligações do mapa, na largura dos cartões. Começa e termina com um traço inteiro, em qualquer espessura; com a ponta que a
// pessoa escolher, desce até ela.
const LARGURA = 262;
const tracos = (px) => 2 * Math.round(21 - 3 * px) - 1; // os cheios e os vazios: linha mais grossa, traços mais compridos
const linhaAMao = (cor, px, { dash, tip }, nota) => {
  const traco = 100 / tracos(px);
  return `${svg(LARGURA, 8, `<path d="M2 6C34 4.6 70 7 118 5.6S206 4 260 ${tip === 'none' ? 6 : 7}" fill="none" stroke="${cor}" stroke-width="${px}" stroke-linecap="round" pathLength="100"${dash ? ` stroke-dasharray="${traco}"` : ''}/>`, nota)} 50% 100%/${LARGURA}px 8px no-repeat`;
};

// A mesma linha embaixo dos nomes das colunas da Lista, com os traços do mesmo tamanho na janela de computador; em outra largura, ela estica.
const NA_LISTA = 1372;
const reguaAMao = (cor, px, { dash }, nota) => {
  const traco = 100 / (2 * Math.round((tracos(px) * NA_LISTA) / LARGURA / 2) + 1);
  return `${svg(NA_LISTA, 8, `<path d="M2 4.8C180 2.8 360 6.6 620 4.6S1080 2.8 1370 4.8" fill="none" stroke="${cor}" stroke-width="${px}" stroke-linecap="round" pathLength="100"${dash ? ` stroke-dasharray="${traco}"` : ''}/>`, nota)} 50% 100%/calc(100% - 28px) 8px no-repeat`;
};

// Os dados são escritos à mão enquanto o título também é; com letra de imprensa escolhida pela pessoa, valem os da fórmula.
const DE_MAO = ['caveat', 'kalam', 'patrick', 'amatic', 'marker', 'quill'];

const receita = ({ S, base }) => {
  const giz = S.text.color;
  const nota = [...S.palette, S.root.bg, S.root.shape, S.box.fill, S.line.color].join(' ');
  // A caixa que a pessoa escolheu vale como ela é. Se tem desenho próprio (balão, rabisco, marca-texto), a mancha sai.
  const semCaixa = S.box.fill === 'none';
  const comPo = semCaixa || S.box.fill === 'solid' || S.box.fill === 'outline';
  const cartao = semCaixa ? misturar(base.area.fundo, giz, 0.03) : base.cartao.fundo;
  // A linha aparece sempre: na coluna, na Lista e no fundo que o cabeçalho ganha quando a pessoa pinta a ideia central.
  const { fundo: chao, linha } = base.cabecalho;
  // Onde o giz some, no fundo ou no cartão claro que a pessoa puser, título e nome viram carvão, e não o cinza no limite da leitura; a linha
  // da Lista, que sairia da cor do fundo, escurece com eles.
  const carvao = (cor, fundo) => (contraste(cor, fundo) < 3 ? legivel(cor, [fundo], 8) : null);
  const tinta = carvao(giz, cartao);
  const tintaDoNome = carvao(S.root.fg, chao || base.coluna.fundo);
  const naLista = misturar(cartao, tinta || giz, tinta ? 0.05 : 0.03);
  const raio = Math.min(22, Math.max(9, S.box.radius || 11));
  // A Caveat tem as minúsculas baixas: pede mais corpo que as outras letras. Trocada a letra, valem as medidas da nova.
  const nomeCaveat = base.nome.fonte === 'caveat';
  const tituloCaveat = base.titulo.fonte === 'caveat';
  // No tamanho em que a tela o mostra (até 28, de meio em meio px), a linha cai em px inteiro. Com menos de 1,25, sem a Caveat, o acento da
  // quarta linha aparecia embaixo da terceira.
  const corpo = Math.min(28, Math.round((base.titulo.tamanho * 20) / 9) / 2);
  return {
    coluna: { padrao: 'none', ...(tintaDoNome && !chao && { texto: tintaDoNome }) },
    cabecalho: {
      ...(tintaDoNome && { texto: tintaDoNome }),
      espessura: S.line.width / 1000, // some da tela, mas acompanha a linha da pessoa: quem a desenha é `sinal`
      sinal: { imagem: linhaAMao(legivel(linha, [chao || base.coluna.fundo], 3), base.cabecalho.espessura, S.line, nota) },
    },
    nome: nomeCaveat ? { tamanho: (base.nome.tamanho * 4) / 3 } : {},
    cartao: { raio, ...(semCaixa && { fundo: cartao, fundoMouse: misturar(cartao, giz, 0.09) }) },
    titulo: { ...(tinta && { cor: tinta }), ...(tituloCaveat && { tamanho: corpo, altura: Math.ceil(corpo * 1.25) / corpo }) },
    dados: { cor: misturar(giz, cartao, 0.18), ...(DE_MAO.includes(S.text.font) && { fonte: 'patrick', tamanho: 13 }) },
    lista: {
      regua: reguaAMao(legivel(linha, [base.area.fundo], 3), base.cabecalho.espessura, S.line, nota),
      // Sem contorno, como o cartão. Mais clara que isto, a base desbota o rosa do atraso.
      ...(semCaixa && { fundo: naLista, borda: naLista }),
      ...(comPo && { imagem: `${po(1400, 360, { cor: giz, forca: 0.16, grao: '.003 .014', giro: 0, nota })} 0 0/max(1400px,100%) 360px` }),
    },
    ...(comPo && {
      sinal: {
        // em `depois`, que a base enfraquece no cartão concluído
        depois: { fundo: `${po(480, 360, { cor: giz, forca: 0.24, grao: '.005 .016', giro: -24, nota })} 50% 100%/480px 360px`, raio: `${raio}px`, alterna: true },
        tintas: [misturar(cartao, giz, 0.08)], // a parte mais clara da mancha
        previa: { imagem: `radial-gradient(ellipse 60% 90% at 72% 30%,${comAlfa(giz, 0.2)},transparent)` },
      },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/lousa.js']);
__m['lib/quadro-por-estilo/brutalista.js'] = {};
(function(exports){
// Brutalista, no quadro. A marca é a sombra dura em dois andares: preta no cartão e da cor da faixa na coluna, com o traço grosso do mapa
// em tudo e maiúsculas largas. Quem troca a sombra ou tira o contorno da caixa vê a troca também na coluna.
const { contraste, ler } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, faixa, base }) => {
  const { fill, border, borderColor, shadow } = S.box;
  const doGalho = borderColor === 'branch';
  // A cor como está em S, sem passar pela base: sem contorno, a base a troca por cinza, e a sombra do mapa continua com ela.
  const traco = !doGalho && ler(borderColor)?.[3] ? borderColor : base.cartao.borda;
  // Ao lado da faixa, o galho diria outra cor: a coluna fica com a do texto. E o traço que some no fundo dá lugar ao da base.
  const daColuna = doGalho ? S.text.color : traco;
  const emCaixa = ['solid', 'outline', 'balloon'].includes(fill); // com outra caixa, o cartão e a Lista são os dela
  const contornada = emCaixa && border > 0 && contraste(daColuna, base.area.fundo) >= 1.5;
  const dura = shadow === 'hard';
  // A faixa cobre o contorno de cima. Uma linha da mesma grossura logo abaixo dela fecha a caixa, por cima da textura que a pessoa puser no fundo.
  const FAIXA = 4; // a altura da faixa, em quadro.css
  const tampa = `linear-gradient(${contornada ? daColuna : base.coluna.borda} ${FAIXA + base.cartao.espessura}px, transparent 0)`;
  const { padrao, tamanho } = base.coluna;
  // A etiqueta é o bloco da ideia central, como o "Passo 1" do mapa. Bloco que não se vê no cartão não serve.
  const bloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] === 1 && contraste(S.root.bg, base.cartao.fundo) >= 3;

  return {
    coluna: {
      ...(border > 0 && { espessura: base.cartao.espessura }),
      ...(contornada && { borda: daColuna }),
      ...(emCaixa && border > 0 && { padrao: padrao === 'none' ? tampa : `${tampa},${padrao}`, tamanho: padrao === 'none' ? 'auto' : `auto,${tamanho}` }),
      ...(dura && { sombra: `6px 6px 0 ${faixa || daColuna}` }), // os 6 px da caixa em destaque do mapa
    },
    cabecalho: { espessura: Math.min(4, Math.max(1, S.line.width)) },
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 16) / 13) }, // 16 px: quem dá nome ao grupo fala mais alto que o título, de 14
    titulo: S.text.caps ? { caixa: 'uppercase', espaco: '.03em' } : {},
    dados: { fonte: 'grotesk', ...(bloco && { etiqueta: S.root.bg, etiquetaTexto: S.root.fg }) },
    ...(dura && emCaixa && {
      cartao: { sombra: `4px 4px 0 ${traco}`, folga: [4, 4], sombraMouse: `6px 6px 0 ${traco}` }, // com o mouse, o bloco sobe até a medida da coluna
      lista: { imagem: `linear-gradient(${traco} 0 0) 0 100%/100% 3px no-repeat, linear-gradient(${traco} 0 0) 100% 0/3px 100% no-repeat` }, // a sombra dura em L, por dentro da linha
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/brutalista.js']);
__m['lib/quadro-por-estilo/neon.js'] = {};
(function(exports){
// Neon, no quadro. A marca é a luz do mapa: a faixa da coluna é um tubo aceso que banha o cabeçalho, e o cartão é preto, com um fio de cor e
// halo largo. Na Lista, onde onze halos cansariam, a luz fica numa barra na ponta esquerda.
const { avivar, claridade, comAlfa, contraste, ler, legivel, misturar, sobre, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, faixa, base }) => {
  const { area, coluna, cartao, cabecalho } = base;
  const escuro = claridade(coluna.fundo) < 0.6;
  const aceso = S.box.shadow === 'glow'; // se a pessoa troca ou tira o brilho da caixa, a luz sai do cabeçalho e do cartão

  // O miolo da caixa do mapa, da cor da tela: só o fio acende. O véu quase cheio conta como cheio: num fundo claro da pessoa, viraria cinza.
  const veu = S.box.fill === 'outline' ? (ler(S.box.bgColor)?.[3] ?? 0) : 0;
  const miolo = veu ? sobre(veu > 0.8 ? comAlfa(S.box.bgColor, 1) : S.box.bgColor, area.fundo) : cartao.fundo;
  const tubo = cartao.borda;
  const paraDentro = `inset 0 0 8px ${comAlfa(tubo, 0.18)}`;
  const texto = legivel(sobre(S.text.color, miolo), [miolo], 4.7);
  const dados = legivel(misturar(texto, miolo, 0.34), [miolo], 4.7);
  const aviso = (fundo) => (claridade(fundo) < 0.6 ? avivar('#ff6b6b', [fundo], 4.7) : legivel('#b42318', [fundo], 4.7)); // o prazo vencido e o limite, como a base os pinta

  // Toda luz que passa atrás de texto cede até ele se ler: o mais forte dos passos em que as letras ainda têm 4,5:1.
  const ate = (maior, letras, fundo, cor) => [1, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1].map((p) => p * maior)
    .find((f) => letras.every((l) => contraste(l, sobre(comAlfa(cor, f), fundo)) >= 4.55)) ?? 0;
  const noMouse = ate(0.14, [dados, aviso(miolo)], miolo, tubo);
  const naLinha = ate(0.18, [dados], misturar(miolo, texto, 0.06), tubo); // conferida na linha já clareada pelo mouse

  // A luz da faixa, avivada em fundo escuro para o azul e o roxo também acenderem. Rente a ela, um clarão de ponta a ponta, como em volta do
  // fio, que acaba antes das letras; daí a luz se abre e cai atrás do nome e do número, já com pouco mais da metade da força.
  // Cinza aceso parece metal, e não neon: em fundo escuro, a luz da faixa sem cor é a dos cartões dela.
  const acesa = faixa && !(escuro && viveza(faixa) < 0.04) ? faixa : tubo;
  const luz = escuro ? avivar(acesa, [coluna.fundo], Math.min(6, contraste('#ffffff', coluna.fundo) / 2)) : acesa;
  const clarao = escuro ? 0.42 : 0.34;
  // O nome branco do mapa some num fundo claro: aí ele é quase preto, e não o cinza em que mal começaria a se ler.
  // Se a pessoa enche a ideia central de cor, o cabeçalho é o bloco dela, com a letra que ela escolheu.
  const nome = [cabecalho.fundo ? coluna.texto : cabecalho.texto, misturar(coluna.fundo, escuro ? '#ffffff' : '#000000', 0.88)].find((c, i) => i || contraste(c, coluna.fundo) >= 4.7);
  const queda = ate(clarao * 0.6, [nome, aviso(coluna.fundo)], coluna.fundo, luz) / 0.6;
  const banhado = [coluna.fundo, ...(aceso ? [sobre(comAlfa(luz, queda * 0.6), coluna.fundo)] : [])];
  // O banho termina na cor da faixa, invisível: a base o reconhece como cor da coluna e não o tira quando a pessoa troca o fundo.
  const banho = `linear-gradient(${comAlfa(luz, clarao)},${comAlfa(luz, clarao * 0.35)} 5px,transparent 14px),radial-gradient(ellipse 78% 100% at 50% 0,${comAlfa(luz, queda)},${comAlfa(luz, queda * 0.35)} 55%,${comAlfa(faixa || luz, 0)})`;

  const sombra = { none: 'none', soft: '0 2px 6px rgba(0,0,0,.2)' }[S.box.shadow]; // a dura e a de papel são as da fórmula
  return {
    coluna: { texto: nome, secundario: legivel(misturar(S.text.color, coluna.fundo, 0.34), banhado, 4.7) },
    cabecalho: { espessura: 0, ...(!cabecalho.fundo && { texto: nome }), ...(aceso && { sinal: { imagem: banho } }) },
    nome: { tamanho: base.nome.tamanho + 3 }, // 16 px, acima do título; acompanha a letra e o tamanho que a pessoa puser
    cartao: {
      fundo: miolo, fundoMouse: sobre(comAlfa(tubo, noMouse), miolo),
      ...(sombra && { sombra }),
      ...(aceso && {
        sombra: `0 0 3px ${comAlfa(tubo, 0.8)},0 0 14px ${comAlfa(tubo, 0.5)},${paraDentro}`,
        sombraMouse: `0 0 4px ${tubo},0 0 18px ${tubo},${paraDentro}`,
      }),
    },
    dados: { cor: dados, fonte: 'grotesk', tamanho: 12 },
    lista: {
      borda: misturar(miolo, tubo, 0.4),
      imagem: `linear-gradient(90deg,${tubo} 0 3px,${comAlfa(tubo, naLinha)} 3px,${comAlfa(tubo, naLinha * 0.4)} 80px,transparent 200px)`,
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/neon.js']);
__m['lib/quadro-por-estilo/terminal.js'] = {};
(function(exports){
// Retrô terminal, no quadro. A marca é a tela de fósforo verde: a ideia central do mapa em bloco cheio e solto no cabeçalho e o tracejado
// mecânico nos cartões. O traço contínuo é o que organiza: a borda da coluna e, na Lista, a régua embaixo dos nomes das colunas. Sem halo, luz nem brilho: tudo é traço.
const { claridade, contraste, legivel, ler, misturar, regua, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, base }) => {
  const { fundo } = base.cartao;
  const chao = base.area.fundo;
  const texto = base.titulo.cor; // o verde do mapa, já legível no cartão
  const contorno = base.cartao.espessura ? base.cartao.borda : texto;
  const fio = S.line.mode === 'branch' ? S.text.color : base.cabecalho.linha; // a linha do mapa, na cor que a pessoa der a ela
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá um bloco: aí vale a fórmula.
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;

  // Com o mouse, o fundo do cartão anda para o verde até onde os dados ainda se leem. Na caixa colorida pela pessoa, vai para longe do texto.
  const dados = misturar(texto, fundo, 0.3);
  const passo = [0.12, 0.09, 0.06].find((p) => contraste(dados, misturar(fundo, texto, p)) >= 4.5);
  const aceso = passo && viveza(fundo) < 0.05 ? misturar(fundo, texto, passo) : misturar(fundo, claridade(texto) > claridade(fundo) ? '#000000' : '#ffffff', 0.15);

  return {
    area: { texto: misturar(S.text.color, chao, 0.3) }, // a força dos dados, também no que fica fora do cartão
    // Contínuo é estrutura, como as ligações do mapa; tracejado é cartão. Fraco, para não disputar com ele.
    coluna: { borda: misturar(chao, fio, 0.4), secundario: misturar(S.text.color, base.coluna.fundo, 0.3) },
    // Canto 9, o dos cartões logo embaixo. Maior, se a pessoa arredondar a ideia central.
    cabecalho: emBloco ? { fundo: S.root.bg, texto: S.root.fg, margem: 9, raio: Math.max(9, base.cabecalho.raio) } : {},
    nome: { tamanho: base.nome.tamanho * 1.2 }, // 15 px, a medida da ideia central; acompanha o ajuste da pessoa
    // O contorno fica um quarto mais fraco que o título: numa coluna cheia, doze linhas tracejadas na mesma força brigariam com os textos.
    // O contorno que a pessoa pinta de outra cor não se confunde com o título e fica inteiro.
    // Com o mouse, o tracejado se fecha em traço contínuo, na força cheia.
    cartao: { ...(base.cartao.espessura && [S.text.color, S.line.color].includes(S.box.borderColor) && { borda: misturar(contorno, fundo, 0.25) }), fundoMouse: aceso, tracoMouse: 'solid', sombraMouse: `0 0 0 1px ${contorno}` },
    titulo: { peso: S.text.weight },
    // O círculo fica um passo atrás do verde cheio, que é do bloco, do título e do "Adicionar".
    dados: {
      fonte: 'jet', cor: dados, etiquetaTexto: misturar(texto, fundo, 0.26),
      circulo: misturar(texto, fundo, 0.2), circuloTexto: fundo, ...(emBloco && { botao: S.root.bg, botaoTexto: S.root.fg }),
    },
    // Onze contornos de ponta a ponta na força do título tremeriam: baixam à metade, e a força vai para a régua.
    lista: {
      ...(base.cartao.espessura && { borda: misturar(contorno, base.lista.fundo, 0.5) }),
      regua: regua(legivel(fio, [chao], 3), base.cabecalho.espessura),
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/terminal.js']);
__m['lib/quadro-por-estilo/pastel.js'] = {};
(function(exports){
// Pastel suave, no quadro. A marca é tom sobre tom: a coluna inteira no tom claro da cor dos seus cartões, como a ideia solta em volta do
// galho no mapa. Sem risco nem bloco no cabeçalho: quem segura o alto da coluna é o nome, maior que os títulos, como a ideia central.
const { claridade, comAlfa, contraste, distancia, matiz, misturar, tom, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, cor, base }) => {
  const pagina = base.area.fundo;
  const cartao = base.cartao.fundo; // a cor do galho, já no ponto em que a letra se lê
  const colorido = viveza(cartao) > 0.04;
  const paginaClara = contraste(pagina, '#18181b') > contraste(pagina, '#ffffff');
  // A paleta forte da pessoa vira pastel antes de tingir a coluna: sem isso, o tom claro dela sairia sujo.
  const suave = colorido ? cartao : tom(cor, Math.max(0, 0.82 - claridade(cor)));
  // Em página clara, a cor sobre quase branco, para não acinzentar; em página escura, um véu da cor já escurecida do cartão.
  const veu = paginaClara ? misturar(misturar(pagina, '#ffffff', 0.85), suave, 0.35) : misturar(pagina, tom(suave, Math.min(0, 0.48 - claridade(suave))), 0.4);
  // O amarelo tão claro vira bege: ele leva mais cor que os outros, até a da manteiga, e quem já a tem fica como está.
  const amarelo = paginaClara && viveza(suave) > 0.04 ? Math.max(0, 1 - Math.abs(matiz(suave) - 90) / 30) : 0;
  const claro = amarelo ? tom(veu, 0.005 * amarelo, 1 + amarelo * Math.max(0, 0.048 / viveza(veu) - 1)) : veu;
  const cheio = colorido || distancia(cartao, suave) < 0.03; // também o cartão cinza, na paleta sem cor da pessoa
  const linha = paginaClara && claridade(cartao) > 0.6 ? claro : cartao; // com a letra clara da pessoa, a linha fica na cor do cartão, e a letra é a dela
  return {
    coluna: { fundo: claro, borda: misturar(claro, paginaClara ? suave : cor, paginaClara ? 0.6 : 0.25) },
    cabecalho: { espessura: 0 },
    nome: { tamanho: Math.min(28, Math.max((base.nome.tamanho * 16) / 13.5, base.titulo.tamanho * 0.9)) }, // 16 px na letra do estilo; com a letra da pessoa, nunca bem menor que os títulos
    cartao: {
      // Com o mouse, o cartão acende: clareia um passo, e a sombra, curta e da cor dele, o levanta. Escurecer tirava a leitura do atraso.
      fundoMouse: cheio ? tom(cartao, 0.02, 0.95) : misturar(cartao, suave, 0.18),
      sombraMouse: `0 4px 10px ${comAlfa(misturar(suave, '#000000', 0.45), 0.28)}`,
    },
    dados: {
      fonte: 'nunito', tamanho: 12.5, cor: misturar(S.text.color, cartao, 0.08),
      // A etiqueta é a mesma cor, mais clara. Com letra clara, quem a faz é a fórmula.
      ...(colorido && claridade(S.text.color) < 0.6 && { etiqueta: misturar(cartao, '#ffffff', 0.6), etiquetaTexto: S.text.color, alerta: misturar(cartao, '#ffffff', 0.6) }),
    },
    // A linha é cheia como o cartão, num tom entre ele e a coluna; o contorno quase some, para não parecer caixa de aviso.
    lista: cheio ? { fundo: misturar(linha, cartao, 0.4), borda: misturar(linha, cartao, 0.7) } : { borda: suave },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/pastel.js']);
__m['lib/quadro-por-estilo/aquarela.js'] = {};
(function(exports){
// Aquarela, no quadro. A marca é a mancha de tinta inteira: o cartão é a própria tinta, clara no meio e carregada na beira, sobre uma folha
// mais clara que a mesa. Sob o nome da coluna, a pincelada que o mapa põe sob a ideia central, na cor dos cartões dela. Na Lista, a
// mesma tinta atrás do título, que se dissolve no papel antes da coluna seguinte.
const { claridade, comAlfa, contraste, misturar, tom } = __m['lib/quadro-por-estilo/pecas.js'];

// Na tabela, a tinta acaba com a coluna do título, em qualquer janela. No celular (janela até 900 px, linha até 866 por dentro) ela passa tanto do fim da
// linha que a parte que se dissolve fica de fora: ali os dados vêm embaixo do título, sobre a tinta.
const ATE_O_TITULO = 'max(43.5% - 88px,min(165%,(867px - 100%)*9999))';
const pincelada = (claro, forte) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none"><defs><radialGradient id="g" cx=".38" cy=".42" r=".7"><stop offset="0" stop-color="${claro}"/><stop offset="1" stop-color="${forte}"/></radialGradient><linearGradient id="f"><stop offset=".62" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient><mask id="m"><path d="M-2 -5H100V105H-2Z" fill="url(#f)"/></mask></defs><path d="M-2 -5H100V105H-2Z" fill="url(#g)" mask="url(#m)"/></svg>`,
)}") 0 0/${ATE_O_TITULO} 100% no-repeat`;

const receita = ({ S, cor, base }) => {
  const mesa = base.area.fundo;
  const noite = contraste(mesa, '#ffffff') > contraste(mesa, '#18181b'); // a pessoa pôs um fundo escuro
  const aguada = S.box.fill === 'watercolor'; // se ela troca a caixa, o cartão e a coluna são os da fórmula; ficam a pincelada e o nome
  const folha = noite || !aguada ? base.coluna.fundo : misturar(mesa, '#ffffff', 0.7);
  // Em fundo escuro com a letra escura do estilo, a mancha continua clara, como no mapa: a água clareia para o branco, e não para a folha.
  const manchaClara = noite && contraste(S.text.color, folha) < 4.7;
  const papel = manchaClara ? '#ffffff' : folha;
  const letraClara = noite && !manchaClara;
  // A paleta que a pessoa escolher pode ser forte demais para a letra: a tinta dilui até ela se ler. Sob letra clara, escurece.
  let tinta = cor;
  const letra = noite ? S.text.color : base.titulo.cor;
  for (let i = 0; i < 40 && contraste(letra, tinta) < (letraClara ? 7 : 5.5); i++) tinta = letraClara ? tom(tinta, -0.02) : misturar(tinta, papel, 0.1);
  const [claro, medio] = [misturar(tinta, papel, 0.62), misturar(tinta, papel, 0.25)];
  const mancha = `radial-gradient(ellipse 85% 110% at 38% 42%,${claro} 0%,${medio} 62%,${tinta} 100%)`;
  // A beira, onde a tinta junta ao secar: o pigmento escorre para baixo e para a direita, e em cima e à esquerda quase não há fio. Na tinta
  // escura, a beira acende.
  const lado = letraClara ? 1 : -1;
  const beira = (fio, forca, esfumado, dentro) => [
    `inset -${fio}px -${fio}px ${fio * 1.5}px ${comAlfa(tom(tinta, 0.13 * lado, 1.25), forca)}`,
    `inset 0 0 ${fio * 2}px ${comAlfa(tom(tinta, 0.1 * lado, 1.25), forca * 0.8)}`,
    `inset -2px -3px ${esfumado}px ${comAlfa(tom(tinta, 0.08 * lado, 1.3), dentro)}`,
  ].join();
  const linha = manchaClara ? misturar(tinta, papel, 0.72) : folha; // na Lista, título e dados se leem na mesma linha
  const naLista = misturar(tinta, linha, 0.35); // o mais forte que a tinta chega na Lista
  const nome = noite && contraste(S.root.fg, folha) < 3 ? misturar(folha, '#ffffff', 0.85) : null; // o nome escuro do mapa some no fundo escuro

  return {
    coluna: { texto: nome, ...(aguada && { fundo: folha, ...(!noite && { borda: misturar(mesa, S.text.color, 0.1) }) }) },
    // A pincelada toma o lugar da divisória: reta embaixo e dissolvida nas pontas, como a do mapa.
    cabecalho: { texto: nome, espessura: 0, sinal: { depois: { margem: 'auto 9px 3px 9px', altura: '9px', fundo: `radial-gradient(ellipse 50% 100% at 50% 100%,${tinta} 0%,${misturar(tinta, folha, 0.35)} 60%,transparent 100%)` } } },
    nome: { tamanho: (base.nome.tamanho * 17) / 14 },
    dados: {
      fonte: 'lora', tamanho: 12, // a letra dos dados do mapa
      // O círculo é a mesma tinta, sem água; a etiqueta, onde a água a levantou.
      ...(!letraClara && { circulo: tom(tinta, Math.max(-0.42, 0.3 - claridade(tinta))), circuloTexto: '#ffffff' }),
      ...(!letraClara && aguada && { etiqueta: comAlfa(misturar(tinta, '#ffffff', 0.9), 0.6) }),
      ...(!noite && { botao: S.text.color }),
    },
    ...(aguada && {
      cartao: {
        fundo: medio, espessura: 0, folga: [0, 0], sombra: beira(1, 0.55, 9, 0.5),
        sombraMouse: `${beira(1.5, 0.75, 12, 0.7)},0 4px 12px ${noite ? 'rgba(0,0,0,.4)' : comAlfa(S.text.color, 0.18)}`,
        contorno: ['22px 16px 20px 13px/20px 22px 14px 18px', '14px 22px 15px 21px/20px 14px 21px 13px', '18px 13px 22px 16px/22px 17px 13px 21px'],
      },
      ...(manchaClara && { titulo: { cor: S.text.color } }),
      lista: { fundo: linha, borda: naLista, imagem: pincelada(misturar(tinta, linha, 0.72), naLista), tinta: naLista },
      sinal: { imagem: mancha, tintas: [tinta, claro], previa: { imagem: mancha } },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/aquarela.js']);
__m['lib/quadro-por-estilo/recorte.js'] = {};
(function(exports){
// Mural de cartolina, no quadro. A marca é a folha da ideia central, presa no alto da coluna com duas fitas e escrita em maiúsculas. O cartão
// é a cartolina de cor cheia do mapa, com a fita que a fórmula já lhe dá e a sombra marrom dura.
const { claridade, comAlfa, contraste, fita, legivel, ler, misturar, sobre, tom, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

// Um pedaço de fita inclinado, inteiro numa folha de 32 por 28: tudo cabe entre a folha amarela e a borda da coluna, que corta o que passa dela.
const pedaco = (giro, cor, sombra) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="32" height="28"><g transform="rotate(${giro} 16 14)"><path d="M2 10h28v10H2z" fill="${sombra}" fill-opacity=".16"/><path d="M2 9h28v10H2z" fill="${cor}" fill-opacity=".72"/><path d="M4 9v10M12 9v10M20 9v10M28 9v10" stroke="#fff" stroke-opacity=".4" stroke-width="4"/></g></svg>`,
)}")`;

// A tira amarela no alto da Lista, de cantos redondos: em degradês, o canto não deforma quando a tela alarga. Vai de borda a borda, como as linhas.
const tira = (cor, raio, alto) => {
  const canto = (x, y) => `radial-gradient(circle at ${x ? 0 : raio}px ${y ? 0 : raio}px,${cor} ${raio - 0.5}px,transparent ${raio}px) ${x ? 'right' : 'left'} ${y ? alto - raio : 0}px/${raio}px ${raio}px no-repeat border-box`;
  return [
    canto(0, 0), canto(1, 0), canto(0, 1), canto(1, 1),
    `linear-gradient(${cor} 0 0) center 0/calc(100% - ${2 * raio}px) ${alto}px no-repeat border-box`,
    `linear-gradient(${cor} 0 0) 0 ${raio}px/100% ${alto - 2 * raio}px no-repeat border-box`,
  ].join();
};

const receita = ({ S, base }) => {
  const { cartao, titulo, coluna } = base;
  const kraft = base.area.fundo;
  // O marrom da sombra é o próprio kraft, bem escuro: em outro fundo, ela segue a cor dele.
  const marrom = tom(kraft, Math.min(0, 0.29 - claridade(kraft)));
  const dura = (x, y) => `${x}px ${y}px 0 ${comAlfa(marrom, 0.32)}`;
  // Num fundo comum, a coluna é o mesmo papel do mural, só um pouco mais escuro; no branco e no escuro, vale a da fórmula.
  const papel = claridade(kraft) > 0.6 && claridade(kraft) < 0.97 ? tom(kraft, -0.03) : coluna.fundo;
  // "+ Adicionar cartão" passa por cima dos furinhos da cortiça, mais escuros que o papel: a leitura é conferida contra eles.
  const secundario = legivel(sobre(S.text.muted, papel), [papel, sobre(S.bg.patternColor, papel)], 4.6);

  // Sem forma, em círculo ou transparente, a ideia central não é uma folha: não há o que prender.
  const folha = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const creme = misturar(S.root.bg, '#ffffff', 0.86); // o papel da tirinha "por Ana Souza", no mapa
  // A fita quase branca some em mural claro, e o canto da folha pareceria cortado: ali ela é bege, de fita crepe, no cabeçalho e no cartão.
  const claro = claridade(kraft) > 0.85;
  const daFita = claro ? misturar(creme, '#a8743c', 0.3) : creme;
  // A fita do cartão sobe 4 px, e não 5: no primeiro da coluna, ela fica solta da sombra do cabeçalho.
  const presa = base.sinal.antes && S.box.fill === 'solid' && (claro ? fita(comAlfa(daFita, 0.72)) : base.sinal);
  const raio = base.cabecalho.raio && Math.min(22, base.cabecalho.raio + 6); // no quadro o canto é mais redondo que os 3 px do mapa

  // A cartolina de cor: o que vale para ela não serve ao cartão branco ou escuro que a pessoa escolher.
  const cartolina = S.box.fill === 'solid' && claridade(titulo.cor) < 0.5 && viveza(cartao.fundo) > 0.05;

  return {
    coluna: { fundo: papel, borda: misturar(papel, S.text.color, 0.14), secundario },
    ...(presa && { sinal: { ...presa, antes: { ...presa.antes, margem: '-4px auto auto calc(50% - 20px)' } } }),
    ...(folha && {
      cabecalho: {
        fundo: S.root.bg, texto: S.root.fg, margem: 9, raio, limite: creme,
        sinal: {
          antes: { margem: '-9px -9.5px auto', altura: '28px', fundo: `${pedaco(-38, daFita, marrom)} left top no-repeat,${pedaco(38, daFita, marrom)} right top no-repeat`, naFrente: true },
          depois: { margem: '0', raio: `${raio}px`, sombra: dura(2, 2) },
        },
      },
    }),
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 15) / 13), caixa: 'uppercase', espaco: '.04em' },
    cartao: {
      contorno: '9px',
      // Com o mouse, o papel se solta do mural: a sombra dura desce, e outra, macia, se abre.
      ...(S.box.shadow === 'paper' && { sombra: dura(2, 3), folga: [2, 3], sombraMouse: `${dura(3, 5)},0 9px 14px ${comAlfa(marrom, 0.26)}` }),
      ...(cartolina && { fundoMouse: tom(cartao.fundo, 0.035, 1.05) }),
    },
    dados: {
      fonte: 'nunito', tamanho: 12.5, cor: misturar(titulo.cor, cartao.fundo, 0.12), circuloTexto: creme, botaoTexto: creme, alerta: creme,
      ...(cartolina && { etiqueta: misturar(cartao.fundo, '#fffaf0', 0.62), etiquetaTexto: titulo.cor }),
    },
    ...(cartolina && {
      lista: {
        fundo: misturar('#fffaf0', cartao.fundo, 0.8), borda: misturar(cartao.fundo, titulo.cor, 0.16),
        // O pé mais escuro é a espessura da cartolina, por cima das listras do papel.
        imagem: `linear-gradient(${comAlfa(marrom, 0.3)} 0 0) 0 100%/100% 2px no-repeat,${fita().imagem}`,
        // Os nomes das colunas usam a cor de texto do mural: se ela não se lê no amarelo, não há tira.
        ...(folha && claridade(kraft) > 0.6 && contraste(base.area.texto, S.root.bg) >= 4.5 && { regua: tira(S.root.bg, 9, 24) }),
      },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/recorte.js']);
__m['lib/quadro-por-estilo/manga.js'] = {};
(function(exports){
// Mangá / HQ, no quadro: a pílula preta da ideia central no alto de cada coluna e o amarelo do "PASSO 1" nas etiquetas. O balão já vem da fórmula.
const { claridade, contraste, legivel, ler, misturar, regua } = __m['lib/quadro-por-estilo/pecas.js'];

// Uma pílula feita de degradês, que não deforma na largura: a cor, a altura e o recuo da esquerda, de cima e da direita.
const pilula = (cor, alto, x, y, d) => {
  const ponta = (lado) => `radial-gradient(circle,${cor} ${alto / 2 - 0.5}px,transparent ${alto / 2}px) ${lado} top ${y}px/${alto}px ${alto}px no-repeat border-box`;
  return [ponta(`left ${x}px`), ponta(`right ${d}px`), `linear-gradient(${cor} 0 0) left ${x + alto / 2}px top ${y}px/calc(100% - ${x + d + alto}px) ${alto}px no-repeat border-box`].join();
};

const receita = ({ S, base }) => {
  const { fundo, borda, espessura, sombra, sombraMouse } = base.cartao;
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const selo = S.badge?.kind === 'stamp';
  // O selo do mapa é amarelo sobre qualquer fundo. Aqui ele é tinta impressa no cartão: leva um pouco da cor do papel.
  const amarelo = misturar('#ffe94a', fundo, 0.04);
  const traco = legivel(borda, [base.area.fundo], 3);
  // Os nomes das colunas da Lista ficam na caixa de destaque do mapa: amarela, contorno e sombra dura de 2 px. Só onde a letra lê nela.
  const naCaixa = selo && claridade(base.area.fundo) > 0.6 && contraste(base.area.texto, amarelo) >= 4.5;
  const caixa = [pilula(amarelo, 20, 2, 2, 4), pilula(traco, 24, 0, 0, 2), pilula(traco, 24, 2, 2, 0)].join();
  // O acento da maiúscula sobe acima da linha: com menos que isto, o da quarta linha do título aparece embaixo da terceira. Em px inteiros.
  const corpo = Math.round(base.titulo.tamanho * 2) / 2;
  return {
    cabecalho: emBloco ? { fundo: S.root.bg, texto: S.root.fg, margem: 9 } : {},
    nome: { tamanho: Math.min(28, base.nome.tamanho * 1.25) }, // 20 px, contra 16 do título do cartão
    titulo: { altura: S.text.font === 'bangers' ? (corpo === 16 ? 25 : Math.ceil(corpo * 1.6)) / corpo : base.titulo.altura, espaco: S.text.font === 'bangers' ? '.03em' : 'normal' }, // a letra pesada e inclinada pede o respiro que o mapa lhe dá
    // A sombra dura do destaque do mapa, só com o mouse: parada, ela é do Brutalista. A caixa em que a pessoa pôs sombra levanta como a fórmula faz.
    cartao: { sombraMouse: sombra === 'none' ? `3px 3px 0 ${legivel(borda, [base.coluna.fundo], 3)}` : sombraMouse },
    dados: selo ? { etiqueta: amarelo, etiquetaTexto: legivel(base.titulo.cor, [amarelo], 12) } : {},
    lista: { regua: naCaixa ? caixa : regua(traco, Math.max(1, Math.floor(espessura))) },
    // Na prévia do painel, uma etiqueta amarela em cada cartãozinho.
    sinal: selo ? { ...base.sinal, previa: { ...base.sinal.previa, imagem: `linear-gradient(${amarelo} 0 0) right 2px center/5px 3px no-repeat` } } : base.sinal,
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/manga.js']);
__m['lib/quadro-por-estilo/selva.js'] = {};
(function(exports){
// Selva, no quadro. A marca é a pílula verde-escura da ideia central, solta no alto de cada coluna, com a sombra macia do mapa e um toco
// de galho que desce dela até o primeiro cartão. Cartão e coluna ficam lisos. Na Lista, a mesma pílula leva os nomes das colunas, e cada
// linha tem um galhinho reto à esquerda, como a barra da caixa de resultado do mapa, e um contorno fraco.
const { avivar, claridade, comAlfa, contraste, ler, misturar, regua } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, cor, base }) => {
  const papel = base.cartao.fundo;
  // Sem forma, em círculo ou transparente, a ideia central não é uma pílula: vale o cabeçalho da fórmula, sem o galho que sairia dela.
  const pilula = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const galho = S.line.mode === 'branch' ? cor : base.cabecalho.linha;
  const px = Math.min(4, Math.max(2, S.line.width));
  // A sombra é da cor do texto; se a pessoa clarear o texto, ela viraria um brilho, e aí é preta.
  const sombra = claridade(S.text.color) < 0.6 ? comAlfa(S.text.color, 0.22) : 'rgba(0,0,0,.4)';
  const sombraDaPilula = `0 3px 8px ${sombra}`;
  // A etiqueta leva a cor do galho, como as caixas de apoio do mapa. Numa paleta clara demais, leva mais dela, até aparecer no cartão.
  let parte = 0.16;
  while (parte < 0.7 && contraste(misturar(papel, cor, parte), papel) < 1.15) parte += 0.06;
  return {
    ...(pilula && {
      cabecalho: {
        fundo: S.root.bg, texto: S.root.fg, margem: 9, limite: papel,
        sinal: {
          antes: { margem: `auto auto -8px calc(50% - ${px / 2}px)`, largura: `${px}px`, altura: '8px', fundo: galho },
          depois: { margem: '0', raio: `${base.cabecalho.raio}px`, sombra: sombraDaPilula },
        },
      },
    }),
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 15) / 13) },
    cartao: { sombraMouse: `0 4px 12px ${sombra}` },
    dados: { fonte: 'work', tamanho: 12, etiqueta: misturar(papel, cor, parte), etiquetaTexto: misturar(S.text.color, papel, 0.2) },
    lista: {
      borda: misturar(papel, cor, 0.5), imagem: `linear-gradient(${cor} 0 0) 4px 50%/3px calc(100% - 20px) no-repeat`,
      // A régua só aparece se a ideia central ficar quase da cor do fundo, onde a base não faz a pílula.
      ...(pilula && { cabecalho: S.root.bg, cabecalhoTexto: S.root.fg, cabecalhoSombra: sombraDaPilula, regua: regua(avivar(S.root.bg, [base.area.fundo], 3), 2) }),
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/selva.js']);
__m['lib/quadro-por-estilo/slide.js'] = {};
(function(exports){
// Slide escuro, no quadro. A marca é a placa branca do título do slide: lisa, no alto de cada coluna e, na Lista, atrás dos nomes das
// colunas, na largura das linhas. O resto é a caixa do mapa: cinza, chapada, sem contorno. Cor, só a da faixa e a dos sinais.
const { avivar, claridade, comAlfa, contraste, distancia, legivel, ler, misturar, regua, sobre } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, base }) => {
  const { area, coluna, cartao, lista } = base;
  const caixa = cartao.fundo;
  const texto = base.titulo.cor;
  const escuro = claridade(caixa) < 0.6;
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá uma placa: aí vale a fórmula.
  const emPlaca = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const recuado = (fundo) => misturar(S.text.color, fundo, 0.38); // o que se lê de longe sem disputar com o título

  // Com o mouse, o cinza clareia só até onde o prazo e o atraso ainda se leem, e quem avisa é o fio neutro em volta.
  const dados = legivel(misturar(texto, caixa, 0.38), [caixa], 4.7);
  const atraso = escuro ? avivar('#ff6b6b', [caixa], 4.7) : legivel('#b42318', [caixa], 4.7); // como a base o pinta
  const doMapa = legivel(sobre(S.text.muted, caixa), [caixa], 4.7); // se a pessoa muda o secundário, é ele que pinta os dados
  const mouse = [0.04, 0.03, 0.02, 0.01].map((p) => misturar(caixa, texto, p)).find((m) => [dados, doMapa, atraso].every((c) => contraste(c, m) >= 4.6)) ?? caixa;
  const fio = `0 0 0 1px ${misturar(cartao.espessura ? cartao.borda : caixa, texto, 0.45)}`;
  const sombra = cartao.sombra === 'none' ? `0 4px 12px ${comAlfa('#000000', escuro ? 0.5 : 0.16)}` : cartao.sombra; // a que a pessoa puser fica

  // Na Lista, a linha se separa pelo próprio cinza. Se ele some no fundo que a pessoa escolheu, ou se ela pôs contorno na caixa, o contorno fica.
  const semContorno = !cartao.espessura && distancia(lista.fundo, area.fundo) >= 0.025;
  return {
    area: { texto: recuado(area.fundo) },
    coluna: { secundario: recuado(coluna.fundo) },
    // O canto é o dos cartões, logo embaixo e na mesma largura. O número e o "⋯" recuam em cinza, como o "por Ana Souza" da placa do mapa.
    cabecalho: emPlaca ? { fundo: S.root.bg, texto: S.root.fg, secundario: misturar(S.root.fg, S.root.bg, 0.4), margem: 9, raio: Math.min(22, Math.max(9, cartao.raio)) } : {},
    nome: { tamanho: (base.nome.tamanho * 15) / 13 }, // 15 px, acima do título; acompanha a letra e o tamanho que a pessoa puser
    // Numa caixa chapada, é o cinza que se vê de longe: o concluído vai a meio caminho da coluna, e a pronta deixa de chamar como a que falta fazer.
    cartao: { fundoMouse: mouse, sombraMouse: `${fio},${sombra}`, concluido: 0.6 },
    // O círculo é o do mapa, cinza-escuro com a sigla clara: claro, no canto do cartão, ele disputaria com a placa.
    dados: {
      cor: dados, tamanho: 12, etiqueta: misturar(caixa, texto, 0.14), etiquetaTexto: misturar(texto, caixa, 0.26),
      circulo: misturar(caixa, texto, 0.22), circuloTexto: texto, ...(emPlaca && { botao: S.root.bg, botaoTexto: S.root.fg }),
    },
    lista: {
      ...(semContorno && { borda: lista.fundo }),
      // A régua é só reserva: aparece se a pessoa deixar a placa quase da cor do fundo, caso em que a base não a desenha.
      ...(emPlaca && { cabecalho: S.root.bg, cabecalhoTexto: S.root.fg, regua: regua(avivar(sobre(S.root.bg, area.fundo), [area.fundo], 3), 3) }),
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/slide.js']);
__m['lib/quadro-por-estilo/colorido.js'] = {};
(function(exports){
// Colorido, no quadro. A marca é o galho do mapa: embaixo do nome da coluna fica o nó redondo e vazado, como embaixo de cada caixa
// do mapa, e dele desce o galho até o primeiro cartão. Não há linha deitada: com o nó, ela parece um controle de volume. O resto fica claro
// e quieto, para a cor ser só do traço. Na Lista, metade do mesmo nó entra pela beira de cada linha, e os nomes das colunas têm embaixo uma
// régua na cor da ideia central, de onde os galhos saem.
const { avivar, comAlfa, ler, misturar, regua, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, cor, base }) => {
  const papel = base.cartao.fundo;
  const cinza = misturar(S.text.color, papel, 0.35);
  // Com a linha de uma cor só (ajuste da pessoa), o galho é o dela.
  const galho = S.line.mode === 'branch' ? cor : base.cabecalho.linha;
  // O traço do mapa, no nó e no galho.
  const px = Math.min(3, Math.max(1.5, base.cabecalho.espessura));
  const no = 6 + 2 * px; // o miolo, vazado, tem 6 px; o contorno soma por fora
  // Na prévia do painel o cabeçalho tem 20 px de altura, e não 44, e encolhe a 40%: ali o nó é menor (miolo de 4 px) e desce mais, para
  // não encostar no risco que faz as vezes do nome. As contas saem do tamanho do cabeçalho; no quadro dão 6 px e -1 px.
  const miolo = 'clamp(4px,100% - 120px,6px)';
  const desce = 'clamp(-3px,100% - 23px,-1px)';
  // O tracejado (ajuste da pessoa) cabe no galho com um vão só.
  const descida = S.line.dash ? `repeating-linear-gradient(${galho} 0 3px,transparent 3px 5px)` : galho;
  // A coluna recolhida (42 px por dentro) não tem cartão para o galho chegar: fica um traço de 26 px embaixo do número. Nas abertas, a conta dá zero.
  const naRecolhida = `linear-gradient(${galho} 0 0) center bottom/max(0px,calc(68px - 100%)) ${px / 2}px no-repeat`;
  // Sem forma, em círculo ou transparente, a ideia central não dá cor para a régua.
  const raiz = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  // Se a pessoa dá uma cor viva à ideia central, a fórmula enche o cabeçalho com ela: aí o galho sobraria por cima, e vale o da fórmula.
  const cheio = !!base.cabecalho.fundo;
  return {
    area: { texto: cinza },
    coluna: { fundo: '#f6f6f7', borda: '#e4e4e7', secundario: cinza },
    cabecalho: cheio ? {} : {
      espessura: S.line.width / 1000, // some com a divisória, também quando a pessoa muda a grossura da linha
      sinal: {
        imagem: naRecolhida,
        // A esquerda do nó é a do nome e dos títulos (21). Ele passa 1 px do cabeçalho, e o galho vai do pé dele ao cartão.
        antes: { margem: `auto auto ${desce} calc(24px - ${miolo}/2)`, largura: miolo, altura: 'clamp(4px,100% - 20px,6px)', borda: `${px}px solid ${galho}`, raio: '99px' },
        depois: { margem: `auto auto -8px ${21 + (no - px) / 2}px`, largura: `${px}px`, altura: '8px', fundo: descida },
      },
    },
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 15) / 13) }, // acima do título, como a ideia central no mapa
    cartao: { fundoMouse: misturar(papel, cor, 0.06), sombraMouse: `0 4px 12px ${comAlfa(cor, 0.24)}` },
    dados: { tamanho: 12, cor: cinza, ...(viveza(papel) < 0.05 && { etiqueta: comAlfa(cor, 0.12) }) }, // no cartão cheio de cor, ela sumiria
    lista: {
      imagem: `radial-gradient(circle at 0 50%,transparent 2.7px,${galho} 3.3px ${2.7 + px}px,transparent ${3.3 + px}px)`,
      ...(raiz && { regua: regua(avivar(S.root.bg, [base.area.fundo], 3), 2) }),
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/colorido.js']);
__m['lib/quadro-por-estilo/c1.js'] = {};
(function(exports){
// Café & caderno, no quadro (da Comunidade, sobre Caderno). A marca é o grifo reto só no pé de cada linha do título, sobre ficha creme
// quadriculada, e o café: na divisória, no fundo das colunas, no grifo da cinza e na régua da Lista. O marca-texto cheio e o canto de caneta são do Caderno.
// Este arquivo é independente: para partir do que já existe em caderno.js, copie de lá e nunca o importe.
const { claridade, comAlfa, contraste, legivel, matiz, misturar, regua, sobre, tom, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

const DE_MAO = ['caveat', 'kalam', 'patrick', 'amatic', 'marker', 'quill'];

const receita = ({ S, cor, faixa, base }) => {
  const papel = base.area.fundo;
  const claro = claridade(papel) > 0.6;
  const pauta = sobre(S.bg.patternColor, papel);
  // Letra escura pede ficha clara, também sobre o fundo escuro que a pessoa puser, e ali a malha da ficha é a mesma cor, clareada. Com letra
  // clara, o cartão é o da fórmula.
  const letraEscura = claridade(S.text.color) < 0.6;
  const daFicha = letraEscura && !claro ? tom(pauta, 0.88 - claridade(pauta), 1.2) : pauta;
  const folha = !letraEscura ? base.cartao.fundo : claro ? misturar(papel, '#ffffff', 0.45) : misturar(daFicha, '#ffffff', 0.8);
  const tinta = legivel(sobre(S.text.color, folha), [folha], 4.7);
  // A coluna é café com leite: um passo mais escura que a da fórmula, para se separar do creme da página e das fichas.
  // No fundo de cor forte que a pessoa puser, só escurece: com mais cor, viraria mostarda.
  const leite = claro ? tom(base.coluna.fundo, -0.025, viveza(papel) > 0.05 ? 1 : 1.3) : base.coluna.fundo;
  // O café é a cor da malha do mapa, mais escura e mais viva.
  const cafe = legivel(tom(pauta, claro ? -0.3 : 0.2, 2.2), [leite, papel], 3);
  // O nome da coluna tem a tinta da ideia central. Onde ela some no fundo que a pessoa puser, vira clara (ou escura), e não um cinza no limite.
  const some = S.root.shape === 'none' && contraste(sobre(S.root.fg, papel), papel) < 4.7;
  const nome = some ? { texto: misturar(papel, claro ? '#000000' : '#ffffff', 0.88) } : {};
  const comMarca = S.box.fill === 'highlight'; // com outra caixa, o cartão e a Lista são os dela

  // O grifo da coluna cinza é caramelo, que não é cor de nenhuma outra: ela não muda quando se cria uma coluna. Se a pessoa tira o café da
  // malha (verde, cinza), vale a escolha da base, para o grifo não repetir o de outra coluna.
  const temCafe = viveza(daFicha) > 0.012 && matiz(daFicha) > 45 && matiz(daFicha) < 105;
  let marca = temCafe && faixa && viveza(faixa) < 0.04 ? tom(daFicha, claridade(daFicha) > 0.6 ? -0.03 : 0, 2.8) : cor;
  for (let i = 0; i < 40 && contraste(tinta, marca) < 4.7; i++) marca = misturar(marca, folha, 0.15);

  // A Caveat é miúda: 22 px no nome e 20 no título. A altura cai em pixel inteiro, para a malha ter o mesmo passo da linha.
  const caveat = S.text.font === 'caveat';
  const corpo = caveat ? Math.min(28, (base.titulo.tamanho * 20) / 18) : base.titulo.tamanho;
  const linha = Math.round(corpo * (caveat ? 1.25 : base.titulo.altura));
  const malha = misturar(folha, daFicha, 0.4);
  // A nota guarda o desenho quando a pessoa muda a paleta, a linha ou a ideia central: sem ela, a base o refaria só nas colunas de cor igual.
  const nota = [S.family, S.palette, S.line.color, S.root.bg].join(' ');
  const grifo = `url("data:image/svg+xml,${encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none"><desc>${nota}</desc><path d="M0 50H100V94H0Z" fill="${marca}"/></svg>`,
  )}") 0 0/100% 100% no-repeat`;
  // As linhas deitadas caem no pé do grifo e, dali para baixo, na linha de base dos dados: a pessoa escreve em cima da pauta.
  const desce = Math.round(12 - linha * 0.16);
  const quadriculado = `linear-gradient(${malha} 1px,transparent 1px) 0 ${desce}px/${linha}px ${linha}px,linear-gradient(90deg,${malha} 1px,transparent 1px) 12px 0/${linha}px ${linha}px`;
  const comMalha = S.bg.pattern === 'grid';

  return {
    coluna: { ...nome, ...(claro && { fundo: leite, borda: misturar(papel, cafe, 0.3) }) },
    cabecalho: { linha: cafe, ...nome },
    ...(base.nome.fonte === 'caveat' && { nome: { tamanho: Math.min(28, (base.nome.tamanho * 22) / 18) } }),
    titulo: { ...(comMarca && { cor: tinta }), ...(caveat && { tamanho: corpo, altura: linha / corpo }) },
    dados: {
      ...(DE_MAO.includes(S.text.font) && { fonte: 'patrick', tamanho: 13 }),
      cor: misturar(tinta, comMarca ? folha : base.cartao.fundo, 0.25),
      ...(comMarca && { etiqueta: misturar(folha, daFicha, 0.5), etiquetaTexto: misturar(tinta, folha, 0.2) }),
    },
    ...(comMarca && {
      // Com o mouse, a ficha clareia: puxada para a cor do grifo, a da coluna cinza sumiria no bege.
      cartao: {
        fundo: folha, ...(letraEscura && { fundoMouse: misturar(folha, '#ffffff', 0.9) }),
        ...(claro && S.box.shadow === 'none' && { sombra: `0 1px 2px ${comAlfa(cafe, 0.22)}`, sombraMouse: `0 2px 6px ${comAlfa(cafe, 0.3)}` }),
      },
      lista: { fundo: folha, borda: daFicha, imagem: 'none', regua: regua(cafe, 2) },
      sinal: {
        marca: grifo,
        tintas: comMalha ? [marca, malha] : [marca],
        ...(comMalha && { imagem: quadriculado }),
        previa: { imagem: 'none', marca: `linear-gradient(transparent 45%,${marca} 45%)` },
      },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c1.js']);
__m['lib/quadro-por-estilo/c2.js'] = {};
(function(exports){
// Vaporwave, no quadro (da Comunidade, sobre Neon). A marca é o horizonte ao anoitecer: três fios separados, ciano, lilás e rosa, no pé do
// cabeçalho e sob os nomes das colunas da Lista. O cartão é um bloco roxo sem contorno, com a cor da coluna só numa luz no pé; em volta da
// coluna, a névoa rosa da ideia central. Nada de luz na faixa nem de halo em volta do cartão: isso é do Neon.
const { avivar, claridade, comAlfa, contraste, distancia, legivel, matiz, misturar, sobre, tom, viveza } = __m['lib/quadro-por-estilo/pecas.js'];
const { STYLES } = __m['lib/styles.js'];

const NEON = STYLES.neon; // de onde o Vaporwave parte: o que difere daqui, na caixa e nas letras, é escolha da pessoa

const receita = ({ S, cor, faixa, faixas, base }) => {
  const pagina = base.area.fundo;
  // Num tom médio, só o branco ou só o preto se lê, e a cor de letra que a pessoa escolheu sumiria. Aí a coluna fica com o tom da fórmula, e o
  // cartão desce em vez de subir. De fábrica há folga de sobra.
  const temFolga = (f) => Math.max(contraste(f, '#ffffff'), contraste(f, '#000000')) >= 6;
  const coluna = temFolga(pagina) ? pagina : base.coluna.fundo;
  const ceu = base.cabecalho.fundo || coluna; // a ideia central que a pessoa encheu de cor é o fundo dos fios
  const galho = (i, fundo) => avivar(sobre(S.palette[i % S.palette.length], fundo), [fundo], 3.1); // só muda de tom em fundo claro da pessoa
  const rosa = galho(0, pagina);
  const forca = Math.min(1.4, Math.max(1, 0.15 / viveza(pagina))); // o fundo já vivo que a pessoa puser não fica ainda mais vivo
  const acima = tom(pagina, 0.11, forca);
  const noite = !temFolga(acima) ? tom(coluna, -0.11, forca) : distancia(acima, coluna) < 0.03 ? tom(coluna, -0.05, forca) : acima; // em branco não há mais claro: ele escurece um pouco
  // O roxo daqui é da caixa de fábrica. A cor que a pessoa dá à caixa fica no cartão e na Lista, também quando ela muda o fundo junto.
  const roxo = S.box.bgColor === NEON.box.bgColor;
  // A letra de fábrica, clara, em página clara viraria um cinza que mal se lê: passa para o lado certo, com o tom da página. A que a pessoa
  // escolheu guarda a cor dela, e anda só até se ler.
  const letra = (c, fundo, daqui) => { const s = sobre(c, fundo); return contraste(s, fundo) >= 4.7 ? s : c !== daqui ? legivel(s, [fundo], 4.7) : misturar(fundo, claridade(fundo) < 0.6 ? '#ffffff' : '#000000', 0.8); };
  const texto = letra(S.text.color, noite, NEON.text.color);

  // A coluna cinza é sempre da primeira cor da paleta, a da malha. Se outra coluna, rosa ou vermelha, já fica com ela, é lavanda, a da letra.
  const doRosa = (f) => { const d = ((matiz(f) - matiz(rosa) + 540) % 360) - 180; return viveza(f) >= 0.04 && d > -40 && d < 60; };
  const cinza = faixa && viveza(faixa) < 0.04 && (faixas?.some(doRosa) ? misturar(texto, noite, 0.25) : S.palette[0]);
  const doPe = S.box.borderColor !== 'branch' ? base.cartao.borda : cinza || cor;
  // A luz corre na beira, entre o cartão e a coluna. Na caixa da pessoa, basta que se veja contra um dos dois para guardar a cor dela.
  const seVe = !roxo && [base.cartao.fundo, coluna].some((f) => contraste(sobre(doPe, f), f) >= 3.1);
  const luz = seVe ? sobre(doPe, coluna) : avivar(sobre(doPe, roxo ? noite : base.cartao.fundo), [roxo ? noite : base.cartao.fundo], 3.1);

  // De cima para baixo: 1, 1 e 2 px, com 2 de vão. Com 1 só, o lilás e o rosa viram uma faixa em tela comum. `recuo` é o que sobra dos dois lados, somado.
  const fio = (c, px, y, recuo) => `linear-gradient(${c} 0 0) center bottom ${y}px/calc(100% - ${recuo}px) ${px}px no-repeat`;
  const horizonte = (fundo, recuo) => [fio(galho(1, fundo), 1, 7, recuo), fio(galho(3, fundo), 1, 4, recuo), fio(galho(0, fundo), 2, 0, recuo)].join();

  const daCaixa = S.box.fill === 'outline'; // com outra caixa, o cartão e a Lista são os dela
  const brilha = S.box.shadow === 'glow'; // sem o brilho, fica só o risco no pé
  // A tinta faz a base enfraquecer a luz do concluído. A luz acaba antes das letras: se o cartão não é o roxo daqui, a tinta vai transparente,
  // e o texto se lê só contra a cor que está ali.
  const tinta = roxo && distancia(base.cartao.fundo, noite) < 0.12 ? misturar(noite, luz, 0.06) : comAlfa(luz, 0);
  const pe = (px) => `linear-gradient(0deg,${luz} ${px}px,transparent ${px}px)`;
  return {
    coluna: {
      fundo: coluna, texto: letra(S.root.fg, coluna, NEON.root.fg), borda: misturar(coluna, rosa, 0.5), secundario: misturar(texto, coluna, 0.34),
      ...(brilha && { sombra: `0 0 6px ${comAlfa(rosa, 0.5)},0 0 16px ${comAlfa(rosa, 0.3)}` }),
    },
    cabecalho: { espessura: 0, texto: letra(S.root.fg, ceu, NEON.root.fg), sinal: { imagem: horizonte(ceu, 18) } },
    nome: { tamanho: base.nome.tamanho + 3 }, // 16 px, acima do título; acompanha a letra e o tamanho que a pessoa puser
    dados: {
      fonte: 'grotesk', tamanho: 12,
      ...(daCaixa && roxo && { cor: misturar(texto, noite, 0.26), etiqueta: comAlfa(texto, 0.12), etiquetaTexto: misturar(texto, noite, 0.2) }),
    },
    lista: {
      regua: horizonte(pagina, 28),
      ...(daCaixa && roxo && { fundo: noite, borda: noite }),
      ...(daCaixa && { imagem: `linear-gradient(0deg,${comAlfa(luz, 0.8)} 2px,${brilha ? `${comAlfa(luz, 0.3)} 2px,transparent 8px` : 'transparent 2px'}) no-repeat border-box` }),
    },
    ...(daCaixa && {
      ...(roxo && { titulo: { cor: texto } }),
      cartao: {
        ...(roxo && { fundo: noite, fundoMouse: tom(noite, 0.045, 1.15) }), espessura: 0, sombra: 'none', concluido: 0.6,
        ...(brilha && { sombraMouse: `0 8px 14px -5px ${comAlfa(luz, 0.6)}` }),
      },
      sinal: {
        // A luz acaba 11 px acima do pé, antes das letras e do círculo. Na linha da Lista, mais fraca e a 8 px.
        imagem: brilha ? `linear-gradient(0deg,${luz} 2px,${comAlfa(luz, 0.42)} 2px,${comAlfa(luz, 0.12)} 7px,transparent 11px)` : pe(2),
        tintas: [tinta],
        previa: { imagem: pe(1.5), sombra: 'none' },
      },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c2.js']);
__m['lib/quadro-por-estilo/c3.js'] = {};
(function(exports){
// Suíço, no quadro (da Comunidade, sobre Brutalista). A marca são planos chapados: a faixa vermelha da ideia central, de ponta a ponta, com o
// nome grande; a coluna em cinza liso, sem contorno; o cartão branco com o traço do mapa; sombra nenhuma. O vermelho só aparece em área com
// letra por cima: dentro de cartão ou de linha, vermelho é sempre aviso.
const { misturar } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, base }) => {
  const vermelho = base.cabecalho.fundo; // vazio se a pessoa tira a cor da ideia central: aí o cabeçalho e a Lista são os da fórmula
  return {
    coluna: { fundo: misturar(base.coluna.fundo, S.text.color, 0.045), espessura: 0 }, // o cinza das listras da caixa de ideia do mapa
    // A faixa da cor da coluna fica nos 4 px de todos: mais grossa, ela tira o nome do meio do vermelho e o campo de renomear a cruza.
    cabecalho: vermelho ? { espessura: 0 } : {},
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 18) / 13) }, // 18 px: "Aguardando cliente" cabe ao lado do aviso de limite (com 20, não); o título do cartão tem 14
    dados: { fonte: 'inter', tamanho: 12, cor: misturar(S.text.color, base.cartao.fundo, 0.46) }, // uma família de letra só
    cartao: { concluido: 0.4, ...(base.cartao.espessura > 0 && S.box.shadow === 'none' && { sombraMouse: `0 0 0 1px ${base.cartao.borda}` }) }, // com o mouse, o traço engrossa 1 px inteiro: meio pixel borra
    lista: vermelho ? { cabecalho: vermelho, cabecalhoTexto: base.cabecalho.texto, cabecalhoRaio: Math.min(12, Math.max(9, base.cartao.raio)) } : {}, // o canto das linhas
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c3.js']);
__m['lib/quadro-por-estilo/c4.js'] = {};
(function(exports){
// Diário de campo, no quadro (da Comunidade, sobre Livro). A marca é a linha de campo do mapa: dois trechos quase retos que se encontram num
// solavanco, sempre na mesma grossura, como quem anota de pé. Ela fica no pé de cada coisa: do nome da coluna, do cartão e da linha da Lista.
const { claridade, comAlfa, legivel, misturar } = __m['lib/quadro-por-estilo/pecas.js'];

const svg = (caixa, ajuste, miolo) => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${caixa}" preserveAspectRatio="${ajuste}">${miolo}</svg>`)}")`;
const traco = (d, cor, px, mais = '') => `<path d="${d}" fill="none" stroke="${cor}" stroke-width="${px}" stroke-linejoin="round" ${mais}/>`;
// O solavanco cai a 60% da largura; na Lista, a 37%, no vão entre "Título" e "Coluna": separa o que a pessoa escreveu dos dados.
const DO_NOME = 'M0 5Q84 4.7 157 1.9C161 1.7 162 6 167 6Q214 5.9 262 4.9'; // na largura da coluna aberta, 262 px: de beira a beira dos cartões
const DO_CARTAO = 'M.3 3.5Q32 3.4 60 1.5C61.5 1.4 61.6 4.5 63.4 4.5Q82 4.5 99.7 4.2'; // os trechos longos correm no meio do pixel: nítidos também na tela comum
const DA_LISTA = 'M0 3.4Q18 3.2 36.4 1.3C36.8 1.2 37 4.2 37.4 4.2Q68 4.1 100 3.4';
const DA_PREVIA = 'M0 3.5H17L18 4.5H30';

const receita = ({ S, cor, base }) => {
  const papel = base.area.fundo;
  const semCaixa = S.box.fill === 'underline'; // se a pessoa deu caixa às ideias, o cartão e a Lista são os dela
  const folha = base.cartao.fundo;
  const tinta = base.titulo.cor;
  const aMao = S.line.shape === 'hand';
  const daLinha = legivel(base.cabecalho.linha, [base.coluna.fundo, papel], 3); // a cor da linha do mapa, levada a aparecer no fundo que a pessoa puser
  // Sob a ideia, o mapa põe a linha na cor do texto ou, com uma cor por galho, na do galho.
  const doPe = S.line.mode === 'branch' ? cor : tinta;
  const grossura = Math.max(1, Math.min(3, S.box.border));
  // Estica com o cartão sem engrossar. Com outra forma de linha no mapa, a mesma linha sem o solavanco; tracejada, se a dele for.
  const risco = (d, c, px, mais = '') => traco(aMao ? d : 'M0 3.5H100', c, px, `vector-effect="non-scaling-stroke"${S.line.dash ? ' stroke-dasharray="6 4"' : ''}${mais}${px > 1.5 ? ` transform="translate(0 ${1.5 - px / 2})"` : ''}`);
  const altura = (px) => (px > 1.5 ? 6 : 5); // a linha que a pessoa engrossa cresce para cima: em 5 px o trecho de baixo saía cortado
  const deitada = (d, c, px = grossura) => svg(`100 ${altura(px)}`, 'none', risco(d, c, px));
  // Na Lista do celular, de uns 300 px, o desenho largo viraria um dente: ali entra o do cartão. A largura que conta é a da própria imagem.
  const naLista = (c) => svg(`100 ${altura(grossura)}`, 'none', `<style>.b{display:none}@media(max-width:600px){.a{display:none}.b{display:inline}}</style>${risco(DA_LISTA, c, grossura, ' class="a"')}${risco(DO_CARTAO, c, grossura, ' class="b"')}`);
  const e = Math.min(3, base.cabecalho.espessura + 0.5); // 1,5 px, e mais se a pessoa engrossar a linha
  const alto = 5.5 + e;
  // a textura do papel também dentro da linha da Lista: a linha lisa a deixava em tiras, só nos vãos e nas margens
  const grao = S.bg.pattern === 'paper' ? `,radial-gradient(${S.bg.patternColor} .6px,transparent .8px) 0 0/7px 7px,radial-gradient(${S.bg.patternColor} .5px,transparent .7px) 0 0/11px 11px` : '';
  return {
    coluna: { padrao: 'none' }, // a textura fica no fundo da tela: nos vãos de 8 px ela parecia sujeira
    ...(aMao && !S.line.dash && S.line.tip === 'none' && !base.cabecalho.fundo && {
      cabecalho: {
        espessura: S.line.width / 1000, // a régua da fórmula some e a linha de campo toma o lugar dela; não é 0 para seguir a grossura que a pessoa puser
        // A recolhida, de 26 px, mostra só o começo do desenho, que é quase reto. O "0px" é a forma que a base lê para tirá-lo de trás do campo ao renomear.
        sinal: { imagem: `${svg(`262 ${alto}`, 'xMinYMax slice', traco(DO_NOME, daLinha, e, `transform="translate(0 ${(e - 1.5) / 2})"`))} center bottom 0px/calc(100% - 2*var(--q-margem)) ${alto}px no-repeat` },
      },
    }),
    nome: { tamanho: base.nome.tamanho + 3 }, // 17 px: no mapa, a ideia central é bem maior que as ideias
    titulo: { peso: S.text.weight, altura: 1.5 }, // 14 px em linhas de 21; o peso é o do mapa, porque quem destaca é o nome da coluna
    dados: {
      etiqueta: misturar(papel, tinta, 0.05), etiquetaTexto: misturar(folha, tinta, 0.84), // o bege da pílula do mapa; a menor letra do cartão, mais escura que o prazo
      circulo: misturar(papel, tinta, 0.18), circuloTexto: tinta, // o par do mapa: bege com letra escura
      botao: daLinha, botaoTexto: folha,
    },
    ...(semCaixa && {
      ...(claridade(folha) > 0.6 && {
        // a folha que se pega clareia e sobe um pouco: na cor do papel, ela recuava para a coluna
        cartao: { fundoMouse: '#ffffff', sombraMouse: `0 1px 2px ${comAlfa(tinta, 0.1)},0 4px 12px ${comAlfa(tinta, 0.16)}` },
      }),
      lista: {
        fundo: papel, borda: papel, fundoMouse: folha,
        imagem: `${naLista(legivel(misturar(papel, doPe, 0.62), [papel], 3))} center bottom 2px/calc(100% - 28px) ${altura(grossura)}px no-repeat${grao}`, // mais clara que a do cartão: são onze seguidas
        regua: `${deitada(DA_LISTA, daLinha, e)} center bottom/calc(100% - 28px) ${altura(e)}px no-repeat`,
      },
      sinal: {
        linha: '0 solid transparent', // não se vê: só pede à base os 6 px que soltam a linha de campo do "p" e do "g" no cartão que tem só o título
        // Espelha num cartão a cada três: com o solavanco sempre no mesmo lugar, a coluna parecia carimbada. Fora de `imagem`, não entra no campo do novo cartão.
        depois: { margem: 'auto 12px 4px', altura: `${altura(grossura)}px`, fundo: `${deitada(DO_CARTAO, legivel(misturar(folha, doPe, 0.75), [folha], 3))} center/100% 100% no-repeat`, alterna: true },
        // começa com o risco do título e é mais clara que ele: em 9 px de altura, a linha escura mostrava degraus de escada
        previa: { imagem: `${svg('30 5', 'none', traco(aMao ? DA_PREVIA : 'M0 4.5H30', legivel(misturar(folha, doPe, 0.6), [folha], 3), 1, 'vector-effect="non-scaling-stroke"'))} center bottom 1px/calc(100% - 8px) 5px no-repeat` },
      },
    }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c4.js']);
__m['lib/quadro-por-estilo/c5.js'] = {};
(function(exports){
// Reunião sóbria, no quadro (da Comunidade, sobre Corporativo). A marca é o galho do mapa, que corre deitado e dobra para cair na caixa: aqui ele
// sai de baixo do nome da coluna e cai no primeiro cartão. O azul-noite da ideia central aparece uma vez só, na placa com os nomes das colunas da
// Lista, e no círculo do responsável. A coluna tem a cor da página, como no mapa, e o cartão é a caixa branca dele.
const { avivar, claridade, comAlfa, contraste, ler, misturar, regua, sobre, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

// A dobra, na forma de linha do mapa, numa folha de 262 por 16: a largura dos cartões e, na altura, até a borda do primeiro. Vai de onde começa
// o texto dele (12) a onde acaba (250). Outra forma de linha que a pessoa escolha fica com a régua da fórmula.
const CURVA = 'M12 1.75H128C206 1.75 250 2.5 250 16';
const DOBRA = { curve: CURVA, arc: CURVA, s: CURVA, round: 'M12 1.75H238Q250 1.75 250 13.75V16', ortho: 'M12 1.75H250V16' };

const receita = ({ S, base }) => {
  const papel = base.area.fundo;
  const folha = base.cartao.fundo;
  const linha = avivar(base.cabecalho.linha, [papel], 3); // o cinza-azulado da linha do mapa, mais escuro ou mais claro só até aparecer no fundo, também no que a pessoa puser
  const e = base.cabecalho.espessura;
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá uma placa.
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  // Na Lista ela pede também um fundo que não seja da mesma cor: sem isso os nomes ficariam soltos, e entra a régua.
  const comPlaca = emBloco && contraste(sobre(S.root.bg, papel), papel) >= 1.5;
  const comGalho = DOBRA[S.line.shape] && S.line.tip === 'none' && !base.cabecalho.fundo;
  // Na prévia do painel tudo vai a 40%: ali a linha engrossa, senão some, e recua para começar junto com o risco do nome.
  const galho = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 262 16" preserveAspectRatio="none"><style>@media(max-width:150px){path{stroke-width:${2 * e}px;transform:translateX(-7px)}}</style>`
    + `<path d="${DOBRA[S.line.shape]}" fill="none" stroke="${linha}" stroke-width="${e}" vector-effect="non-scaling-stroke"${S.line.dash ? ' stroke-dasharray="6 4"' : ''}/></svg>`;
  const dados = misturar(S.text.muted, S.text.color, 0.18); // o cinza-azulado do mapa, mais firme: 6,2:1 no cartão
  return {
    area: { texto: dados },
    coluna: { fundo: papel, borda: misturar(papel, S.box.borderColor, 0.6), secundario: dados },
    cabecalho: comGalho ? {
      espessura: S.line.width / 1000, // a régua da fórmula some; não é 0 para seguir a grossura que a pessoa puser
      // Na prévia o cabeçalho tem 20 px, e não 44: a dobra fica mais baixa, para não passar pelo risco que faz as vezes do nome.
      sinal: { depois: { margem: 'auto 9px -8px 9px', altura: 'clamp(11px,100% - 28px,16px)', fundo: `url("data:image/svg+xml,${encodeURIComponent(galho)}") 0 0/100% 100% no-repeat` } },
    } : {},
    nome: { tamanho: base.nome.tamanho + 2 }, // 15 px, acima do título do cartão, como a ideia central no mapa
    // Com o mouse o cartão continua branco e sobe: qualquer cor o levaria para a da página. No fundo escuro, a sombra é a da fórmula.
    cartao: { fundoMouse: folha, ...(claridade(papel) > 0.6 && { sombraMouse: `0 6px 16px ${comAlfa(S.root.bg, 0.14)}` }) },
    dados: {
      fonte: 'inter', tamanho: 12.5, cor: dados,
      // Do cinza do texto, e não da linha: a linha laranja da pessoa deixaria as etiquetas rosadas, perto do vermelho do atraso.
      ...(viveza(folha) < 0.05 && { etiqueta: misturar(folha, S.text.muted, 0.13), etiquetaTexto: misturar(S.text.muted, S.text.color, 0.6) }), // no cartão cheio de cor, ela sumiria
      ...(emBloco && { circulo: S.root.bg, circuloTexto: S.root.fg }), // dele sai também a cor do botão "Adicionar"
    },
    lista: {
      fundoMouse: misturar(folha, S.text.muted, 0.15), // separa-se do branco da linha e do fundo da página; do cinza do texto, como as etiquetas, e não do contorno, que a pessoa pode pôr laranja
      // A placa tem o canto das linhas logo abaixo (de 9 a 12 px), ou o da ideia central, se for mais redondo.
      ...(comPlaca ? { cabecalho: S.root.bg, cabecalhoTexto: S.root.fg, cabecalhoRaio: Math.max(9, Math.min(12, S.box.radius), S.root.radius) } : { regua: regua(linha, e) }),
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c5.js']);
__m['lib/quadro-por-estilo/c6.js'] = {};
(function(exports){
// Floresta, no quadro (da Comunidade, sobre Selva). A marca é a forquilha: embaixo do nome corre o tronco, no verde-escuro da ideia central,
// e dele saem dois galhos mais finos, já na cor do cartão, que descem em curva até o primeiro deles, como os ramos no mapa. O nome fica
// direto no papel, sem bloco. O cartão é papel reciclado, um passo mais escuro que o branco, e liso: com fiapos desenhados, parecia sujo.
// Na Lista, o tronco corre reto embaixo dos nomes das colunas, e as linhas são a mesma folha.
const { avivar, claridade, contraste, ler, misturar, regua, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

// Na prévia do painel o desenho sai com uns 95 px de largura e ainda é reduzido a 40%: ali o traço engrossa, para chegar à tela com 1 px.
const PREVIA = '<style>@media(max-width:150px){.t{stroke-width:2.6px}.g{stroke-width:3px}}</style>';
const svg = (largura, altura, traco) => `url("data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${largura} ${altura}" preserveAspectRatio="none">${PREVIA}<g fill="none" stroke-linecap="round">${traco}</g></svg>`,
)}")`;
// As classes: t, o tronco; g, os galhos; r, o traço da recolhida, que tem 26 px e não pode cair na regra da prévia.
const risco = (classe, d, cor, px, mais = '') => `<path class="${classe}" vector-effect="non-scaling-stroke" d="${d}" stroke="${cor}" stroke-width="${px}"${mais}/>`;

const receita = ({ S, cor, base }) => {
  const coluna = base.coluna.fundo;
  // A folha reciclada só existe sobre o cartão claro e sem cor; o que a pessoa escurecer ou colorir fica como ela pôs.
  const claro = claridade(base.area.fundo) > 0.7 && claridade(base.cartao.fundo) > 0.7 && viveza(base.cartao.fundo) < 0.05;
  const folha = claro ? misturar(base.cartao.fundo, base.area.fundo, 0.4) : base.cartao.fundo;
  // Sem forma, em círculo ou transparente, a ideia central não dá cor ao tronco: vale a divisória da fórmula. Com cor viva, a fórmula
  // enche o cabeçalho com ela, e o tronco sumiria por cima.
  const raiz = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  const forquilha = raiz && !base.cabecalho.fundo;
  const tronco = avivar(S.root.bg, [coluna], 3);
  // O galho tem a cor do contorno do cartão em que entra. Com a linha de uma cor só (ajuste da pessoa), vale a dela, também no tracejado.
  const galho = S.line.mode === 'branch' ? avivar(cor, [coluna], 3) : avivar(base.cabecalho.linha, [coluna], 3);
  const tracejado = S.line.dash ? ' stroke-dasharray="5 4"' : '';
  const px = Math.min(4, Math.max(2, S.line.width));
  const fino = px - 1;
  // O pé do tronco fica sempre a 6 px do pé do cabeçalho, em pixel inteiro: pelo meio, a linha de 4 px saía borrada, com um ponto na emenda.
  const eixo = 4 - px / 2;
  // Os dois galhos, um sobre o outro, têm a grossura do tronco: o de cima segue o alto dele e o de baixo, o pé. Assim não há degrau na emenda.
  const [cima, baixo] = [eixo - (px - fino) / 2, eixo + (px - fino) / 2];
  // O verde passa à cor do cartão aos poucos, logo depois da ponta do tronco: de uma vez, parecia um corte; antes dela, a ponta vira um nó.
  const passagem = `<linearGradient id="v" gradientUnits="userSpaceOnUse" x1="70" x2="110" y1="0" y2="0"><stop stop-color="${tronco}"/><stop offset="1" stop-color="${galho}"/></linearGradient>`;
  const ramo = (d) => risco('g', d, 'url(#v)', fino, tracejado);
  // O galho longo começa a descer cedo, para passar com respiro embaixo do "⋯".
  const desenho = passagem + ramo(`M66 ${cima}H168C222 ${cima} 244 5 244 18`) + ramo(`M66 ${baixo}C102 ${baixo} 116 6 116 18`) + risco('t', `M${12 + px / 2} ${eixo}H67`, tronco, px);
  // O círculo é claro, como o do mapa. A sigla tem a cor da ideia central ou, se ela não se lê ali, a do texto.
  const circulo = (c) => misturar(folha, c, 0.25);
  const sigla = raiz && contraste(S.root.bg, circulo(S.root.bg)) >= 4.7 ? S.root.bg : S.text.color;
  return {
    coluna: { padrao: 'none' }, // os pontos do papel ficam no chão; atrás do nome e nos vãos, sujavam
    ...(forquilha && {
      cabecalho: {
        espessura: S.line.width / 1000, // some com a divisória, também quando a pessoa muda a grossura da linha
        sinal: {
          // Só na recolhida, que não tem cartão para os galhos: o tronco, com 26 px. Nas abertas, a conta dá zero.
          imagem: `${svg(26, px, risco('r', `M${px / 2} ${px / 2}H${26 - px / 2}`, tronco, px))} center calc(100% - 6px)/max(0px,calc(68px - 100%)) ${px}px no-repeat`,
          // De 10 px acima do pé do cabeçalho até o alto do cartão, na largura dele. Na prévia do painel o cabeçalho tem 20 px, e não 44:
          // ali o desenho é mais baixo, para o tronco cair numa fileira só de pixels, com respiro embaixo do risco que faz as vezes do nome.
          depois: { margem: 'auto 9px -8px 9px', altura: 'clamp(10.7px,100% - 26px,18px)', fundo: `${svg(262, 18, desenho)} 0 0/100% 100% no-repeat` },
        },
      },
    }),
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 15) / 13) }, // acima do título, como a ideia central no mapa
    cartao: { fundo: folha, ...(claro && { fundoMouse: base.cartao.fundo }) }, // com o mouse, a folha clareia até o branco do mapa
    dados: {
      fonte: 'work', tamanho: 12,
      ...(claro && { etiqueta: coluna, etiquetaTexto: misturar(S.text.color, folha, 0.2) }), // o verde-folha da caixa de resultado do mapa
      ...(claro && { circulo: circulo(sigla), circuloTexto: sigla }),
      ...(raiz && { botao: S.root.bg, botaoTexto: S.root.fg }),
    },
    lista: {
      fundo: folha, borda: misturar(folha, cor, 0.5),
      ...(raiz && { regua: regua(avivar(S.root.bg, [base.area.fundo], 3), fino) }), // de ponta a ponta da tela, a grossura do tronco pesaria
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c6.js']);
__m['lib/quadro-por-estilo/c7.js'] = {};
(function(exports){
// Matrix, no quadro (da Comunidade, sobre Retrô terminal). A única luz da tela é a linha do mapa: fina, contínua e acesa, embaixo do nome de cada
// coluna e dos nomes da Lista. O resto é verde seco sobre preto: sem bloco no cabeçalho, sem halo no cartão e sem moldura na Lista.
const { claridade, comAlfa, contraste, legivel, ler, misturar, tom, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, base }) => {
  const { fundo } = base.cartao;
  const chao = base.area.fundo;
  const verde = base.titulo.cor; // o texto do mapa, já legível no cartão
  const contorno = base.cartao.espessura ? base.cartao.borda : verde;
  // A linha do mapa, na cor que a pessoa der a ela. Se cada galho tem a sua, ela fica neutra: a do texto, um passo atrás.
  const fio = legivel(S.line.mode === 'branch' ? misturar(S.text.color, chao, 0.2) : base.cabecalho.linha, [chao, base.coluna.fundo], 3);
  const acesa = S.line.glow; // sem o brilho da linha no mapa, a linha fica e a luz sai
  const ideiaCheia = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;

  // O bloco só existe se a pessoa pinta a ideia central de uma cor que não é a do texto nem a da linha. Aí a luz sai de trás do nome e fica embaixo dele.
  const emBloco = !!base.cabecalho.fundo && ![S.text.color, S.line.color].includes(S.root.bg);

  // Com o mouse, o fundo anda para o verde até onde os dados ainda se leem. Na caixa colorida pela pessoa, vai para longe do texto.
  const dados = misturar(verde, fundo, 0.3);
  const passo = [0.1, 0.08, 0.06].find((p) => contraste(dados, misturar(fundo, verde, p)) >= 4.5);
  const colorida = viveza(fundo) >= 0.05;
  const aceso = passo && !colorida ? misturar(fundo, verde, passo) : misturar(fundo, claridade(verde) > claridade(fundo) ? '#000000' : '#ffffff', 0.15);

  // A luz em volta da linha, na força do mapa: forte rente ao traço, some a 10 px e dá a volta nas duas pontas, sem corte reto.
  // O `calc` da largura é para a prévia do painel: com `8px` puro, ela toma a luz por um desenho de tamanho fixo e a tira do lugar.
  // `alto` é até onde ela vai de cada lado; `onde`, a beira do traço (bottom, top) ou o meio dele (center); `recuo`, onde ela começa, 8 px antes da ponta do traço.
  const luz = (onde, alto, recuo) => {
    const cai = `${comAlfa(fio, 0.38)},${comAlfa(fio, 0.25)} 30%,${comAlfa(fio, 0.08)} 65%,${comAlfa(fio, 0)}`;
    const altura = onde === 'center' ? alto * 2 : alto;
    const ponta = (lado, dentro) => `radial-gradient(8px ${alto}px at ${dentro} ${onde},${cai}) ${lado} ${recuo}px ${onde === 'top' ? 'top' : 'bottom'}/calc(8px) ${altura}px no-repeat`;
    const meio = onde === 'center' ? [`linear-gradient(to top,${cai}) center bottom ${alto}px`, `linear-gradient(${cai}) center bottom`] : [`linear-gradient(to ${onde === 'top' ? 'bottom' : 'top'},${cai}) center ${onde}`];
    return [...meio.map((m) => `${m}/calc(100% - ${2 * recuo + 16}px) ${alto}px no-repeat`), ponta('left', 'right'), ponta('right', 'left')].join();
  };
  // A prévia do painel mostra o pé do cabeçalho a 40%, e ali o traço de 1 px quase some. Esta camada o repõe com 1 px cheio só nela, onde a
  // caixa tem 20 px de altura; no quadro, com 40 ou mais, a conta dá zero. A linha que a pessoa tracejou fica sem ela, que taparia os vãos.
  const naPrevia = S.line.dash ? '' : `linear-gradient(${fio} 0 0) center bottom/calc(100% - 15px) clamp(0px,calc((40px - 100%) / 8),2.5px) no-repeat,`;
  // Na Lista, o traço sobe 5 px: o bloco dos nomes corta em 30 px, e a luz precisa dos dois lados.
  const traco = base.cabecalho.espessura;
  const reguaAcesa = [`linear-gradient(${fio} 0 0) center bottom 5px/calc(100% - 28px) ${traco}px no-repeat`, ...(acesa ? [luz('center', 5 + traco / 2, 6)] : [])].join();

  // A linha da Lista é uma tira sem moldura, um passo mais clara que o cartão. Caixa colorida pela pessoa fica na cor dela, e caixa clara, com o
  // contorno da fórmula: branco sobre papel, a tira sumiria.
  const tira = colorida ? fundo : misturar(fundo, verde, 0.09);
  const emTiras = claridade(fundo) < 0.6;
  const passoTira = [0.13, 0.1].find((p) => contraste(dados, misturar(tira, verde, p)) >= 4.5) ?? 0.07;

  // O tracejado é o da caixa do mapa, mais fraco que o título e que a linha acesa. O contorno que a pessoa pinta de outra cor fica inteiro.
  // Com o mouse, ele se fecha num traço contínuo de 2 px, sem luz: o anel de fora tem o tom que a fórmula dá ao contorno com o mouse.
  const recuada = base.cartao.espessura && [S.text.color, S.line.color].includes(S.box.borderColor) ? misturar(contorno, fundo, 0.35) : null;
  const parado = recuada || contorno;
  const anel = viveza(parado) >= 0.05 ? tom(parado, contraste(fundo, '#ffffff') > contraste(fundo, '#18181b') ? 0.05 : -0.07, 1.1) : contorno;

  return {
    area: { texto: misturar(S.text.color, chao, 0.3) },
    coluna: { borda: misturar(base.coluna.fundo, fio, 0.3), secundario: misturar(S.text.color, base.coluna.fundo, 0.3) },
    cabecalho: {
      ...(!emBloco && { fundo: comAlfa(S.root.bg, 0), texto: base.coluna.texto }), linha: fio,
      ...(acesa && { sinal: { ...(!emBloco && { imagem: naPrevia + luz('bottom', 10, 1) }), antes: { margem: 'auto 1px -7px 1px', altura: '7px', fundo: luz('top', 7, 0) } } }),
    },
    nome: { tamanho: base.nome.tamanho * 1.2 }, // 15 px, a medida da ideia central; acompanha o ajuste da pessoa
    cartao: {
      ...(S.box.shadow === 'none' && { sombra: 'none' }),
      ...(recuada && { borda: recuada }),
      fundoMouse: aceso, tracoMouse: 'solid', sombraMouse: `0 0 0 1px ${anel}`,
    },
    titulo: { peso: S.text.weight },
    // O círculo é escuro com a sigla verde, como no mapa: não disputa com o título, nem com o riscado do concluído.
    dados: {
      fonte: 'jet', cor: dados, etiquetaTexto: misturar(verde, fundo, 0.26),
      circulo: misturar(fundo, verde, 0.21), circuloTexto: misturar(verde, fundo, 0.26), ...(ideiaCheia && { botao: S.root.bg, botaoTexto: S.root.fg }),
    },
    lista: { ...(emTiras && { fundo: tira, borda: tira, fundoMouse: colorida ? aceso : misturar(tira, verde, passoTira) }), regua: reguaAcesa },
    ...(S.box.shadow === 'none' && { sinal: { ...base.sinal, previa: { ...base.sinal.previa, sombra: 'none' } } }), // sem halo também nos cartõezinhos do painel
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c7.js']);
__m['lib/quadro-por-estilo/c8.js'] = {};
(function(exports){
// Algodão doce, no quadro (da Comunidade, sobre Pastel suave). A marca é a cápsula do alto da coluna, que vai do rosa ao azul passando pelo
// lilás, os três primeiros galhos do mapa, sobre uma coluna branca. Na Lista, cada linha desfaz a sua cor no branco. O cartão fica liso:
// com degradê nele, a cor da coluna deixaria de ser uma só.
const { claridade, comAlfa, contraste, distancia, matiz, misturar, sobre, tom, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

// Quanto da cor do cartão fica na cápsula. Com ela inteira, as pontas se confundem com o cartão rosa e com o azul, e a cápsula parece o primeiro deles.
const FORCA = 0.75;
const CENTRAL = '#3d3a4a'; // a ideia central de fábrica: com outra, a cor da pessoa toma o lugar da cápsula
/** De uma cor à outra na roda, pelo lado mais curto, em graus. */
const volta = (de, ate) => ((matiz(ate) - matiz(de) + 540) % 360) - 180;

const receita = ({ S, n, cor, faixa, faixas, base }) => {
  const pagina = base.area.fundo;
  const paginaClara = contraste(pagina, '#18181b') > contraste(pagina, '#ffffff');
  const branco = misturar(pagina, '#ffffff', 0.92); // guarda um nada da página, e assim acompanha a que a pessoa puser
  const texto = sobre(S.text.color, pagina);
  const letraEscura = claridade(texto) < 0.6;
  const galho = (i) => sobre(S.palette[i % S.palette.length], '#ffffff');
  // A cor do galho até onde a letra se lê, como a fórmula faz nos cartões: a paleta forte da pessoa vira doce antes de entrar no degradê.
  const doce = (c) => { let x = c; for (let i = 0; i < 60 && contraste(texto, x) < 6; i++) x = tom(x, letraEscura ? 0.01 : -0.01); return x; };

  // O meio é o terceiro galho, se a cor dele fica entre as pontas; senão, a mistura delas, reavivada. Outra cor ali deixaria o degradê encardido.
  const [rosa, azul] = [doce(galho(0)), doce(galho(1))];
  const lugar = volta(rosa, galho(2)) / volta(rosa, azul);
  const mistura = misturar(rosa, azul, 0.5);
  const lilas = doce(lugar > 0.2 && lugar < 0.8 ? galho(2) : tom(mistura, 0, Math.min(2.5, (viveza(rosa) + viveza(azul)) / 2 / Math.max(0.001, viveza(mistura)))));
  const cheias = [rosa, lilas, azul];
  const paradas = cheias.map((c) => misturar(letraEscura ? '#ffffff' : '#000000', c, FORCA));
  // O fundo do bloco, atrás do degradê, é a parada em que o nome menos se lê.
  const pior = paradas.reduce((a, b) => (contraste(texto, b) < contraste(texto, a) ? b : a));
  const degrade = (cs) => `linear-gradient(90deg,${cs.join()})`;

  // A primeira coluna cinza é rosa, como o primeiro galho do mapa, menos quando outra, rosa ou vermelha, já fica com ele. As outras cinzas
  // seguem com a sua cor; a que ficaria também com o rosa leva o último galho.
  const cinza = (f) => viveza(f) < 0.04;
  const doRosa = (f) => !cinza(f) && volta(rosa, f) > -40 && volta(rosa, f) < 60;
  const troca = faixa && cinza(faixa) && !faixas?.some(doRosa)
    && (!faixas || faixas.findIndex(cinza) === n ? galho(0) : sobre(cor, '#ffffff') === galho(0) && galho(S.palette.length - 1));
  const daCaixa = S.box.fill === 'solid' && S.box.bgColor === 'branch'; // com outra caixa, o cartão e a Lista são os dela
  const cheio = daCaixa && troca ? doce(troca) : base.cartao.fundo;
  // O último galho é um salmão que, ao lado da coluna rosa, parece erro: com um pouco do quinto, vira pêssego e se separa dela.
  const salmao = daCaixa && distancia(cheio, doce(galho(S.palette.length - 1))) < 0.01 && distancia(cheio, rosa) < 0.06 && distancia(cheio, rosa) > 0.01;
  const cartao = salmao ? misturar(cheio, doce(galho(4)), 0.35) : cheio;
  const sumiria = !base.cartao.espessura && distancia(cartao, branco) < 0.03; // cartão branco da pessoa: a coluna volta a ser a da fórmula
  const fim = paginaClara ? branco : misturar('#ffffff', cartao, 0.3); // onde a cor da linha da Lista acaba

  const claro = daCaixa && letraEscura && contraste(texto, cartao) >= 4.5; // na página escura, a letra que a pessoa troca pode escurecer o cartão
  const clarinho = misturar(cartao, '#ffffff', 0.85);
  // Cinco paradas numa curva: com três, a cor caía depressa até o meio e deixava uma quina atrás do texto.
  const some = [[1, 0], [0.72, 20], [0.45, 40], [0.2, 65], [0, 100]].map(([a, onde]) => `${comAlfa(cartao, a)} ${onde}%`);

  // A cápsula não tem divisória: a grossura, o tracejado e a cor única da linha do mapa vão para o contorno da coluna, e a seta, para o pé dela.
  const deUmaCor = S.line.mode !== 'branch' && sobre(S.line.color, pagina);
  const branca = paginaClara && !sumiria;
  const contorno = {
    espessura: Math.min(2, Math.max(1, Math.round(S.line.width / 2.5))), traco: S.line.dash ? 'dashed' : 'solid',
    ...(deUmaCor && { borda: misturar(branca ? branco : base.coluna.fundo, deUmaCor, 0.5) }),
  };
  const central = sobre(S.root.bg, '#ffffff') !== CENTRAL;
  const corDaSeta = central ? base.cabecalho.fundo : misturar(paradas[0], paradas[1], 0.2); // sem bloco, a seta é a da fórmula
  const seta = S.line.tip === 'arrow' && corDaSeta && { depois: { margem: 'auto auto -5px 18px', largura: '12px', altura: '6px', fundo: corDaSeta, recorte: 'polygon(0 0,100% 0,50% 100%)' } };

  return {
    coluna: {
      ...(branca && { fundo: branco, borda: misturar(branco, lilas, Math.min(1, 0.072 / Math.max(0.001, viveza(lilas)))), secundario: misturar(texto, branco, 0.22) }),
      ...contorno,
    },
    cabecalho: central ? { margem: 9, raio: 18, ...(seta && { sinal: seta }) } : {
      fundo: pior, texto, secundario: misturar(texto, pior, 0.12), margem: 9, raio: 18, limite: letraEscura ? '#ffffff' : '#000000',
      sinal: { imagem: degrade(paradas), ...seta },
    },
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 16) / 13.5) }, // 16 px na letra do estilo, dois acima do título do cartão
    cartao: { ...((salmao || (daCaixa && troca)) && { fundo: cartao }), sombraMouse: `0 4px 12px ${comAlfa(misturar(cartao, texto, 0.45), 0.3)}` },
    dados: {
      fonte: 'nunito', tamanho: 12.5, cor: misturar(texto, cartao, 0.08),
      // O atraso e o "Bloqueado" vão na mesma pílula clara: soltos, o vermelho deles se perde no cartão rosa.
      ...(claro && { etiqueta: clarinho, etiquetaTexto: texto, alerta: clarinho }),
    },
    lista: {
      // A mesma cápsula, nos nomes das colunas.
      ...(!central ? { cabecalho: pior, cabecalhoTexto: texto, cabecalhoRaio: 16, cabecalhoImagem: degrade(paradas) }
        : base.cabecalho.fundo && { cabecalho: base.cabecalho.fundo, cabecalhoTexto: base.cabecalho.texto, cabecalhoRaio: 16 }),
      // A cor se desfaz em transparente, e não em branco, para o fundo do mouse aparecer por baixo.
      ...(claro && {
        fundo: fim, borda: misturar(fim, cartao, 0.8), fundoMouse: misturar(fim, cartao, 0.3), tinta: cartao,
        imagem: `${degrade(some)} no-repeat border-box`,
      }),
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c8.js']);
__m['lib/quadro-por-estilo/c9.js'] = {};
(function(exports){
// Revista, no quadro (da Comunidade, sobre Editorial). A marca é o fio em pé do "olho" da revista, que no mapa fica à esquerda das notas: uma linha
// preta, reta e fina, desce à esquerda de cada coluna, sem caixa em volta. Na Lista, o mesmo fio separa o título dos dados.
const { claridade, comAlfa, distancia, legivel, misturar, sublinhado } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, base }) => {
  const papel = base.area.fundo;
  const tinta = base.titulo.cor;
  const folha = base.cartao.fundo;
  const e = Math.round(base.cabecalho.espessura); // 1 px, ou a grossura que a pessoa puser na linha; inteira, para a tela comum não borrar a beira do fio
  const fio = legivel(base.cabecalho.linha, [papel], 3); // a cor da linha do mapa, levada a aparecer no fundo que a pessoa puser
  const manchete = S.root.shape === 'none'; // com fundo ou forma na ideia central, o cabeçalho é o da fórmula
  const semCaixa = S.box.fill === 'underline'; // com outra caixa, o cartão é o dela
  const leve = semCaixa || (!base.cartao.espessura && distancia(folha, papel) < 0.03); // sem o cinza da coluna, o cartão da cor da página precisa de contorno
  const textura = base.coluna.padrao !== 'none'; // a do papel que a pessoa escolher continua embaixo do fio

  // Na Lista larga, no meio do vão entre "Título" (3 de 6,9 partes) e "Coluna"; na do celular (até 900 px de tela), em pé à esquerda do texto.
  const noVao = `linear-gradient(${fio} 0 0) calc(43.478% - 88px) 0/min(${e}px,max(0px,100% - 866px)) 100% no-repeat`;
  const noCelular = `linear-gradient(${fio} 0 0) 6px 50%/min(${e}px,max(0px,867px - 100%)) calc(100% - 24px) no-repeat`;
  return {
    coluna: {
      fundo: papel, espessura: 0,
      raio: 9, // o menor canto: a 1 px da beira, o fio nasce encostado na faixa, e o anel de quem recebe um cartão o cobre
      // O `none` na frente é para a prévia do painel, que reduz a 40% o desenho que começa por uma linha: ali o fio sumiria.
      padrao: `none,linear-gradient(90deg,transparent 1px,${fio} 1px ${1 + e}px,transparent ${1 + e}px)${textura ? `,${base.coluna.padrao}` : ''}`,
      tamanho: `auto,100% 100%${textura ? `,${base.coluna.tamanho}` : ''}`,
    },
    cabecalho: { ponta: 'none', ...(manchete && { espessura: S.line.width / 1000 }) }, // a régua some; não é 0 para seguir a grossura que a pessoa puser
    nome: { tamanho: base.nome.tamanho + 2 }, // 16 px, acima do título do cartão
    titulo: { altura: 20 / 14 },
    ...(leve && {
      cartao: {
        espessura: 1, borda: legivel(misturar(papel, tinta, 0.14), [papel], 1.35), sombra: 'none', fundoMouse: folha,
        ...(claridade(papel) > 0.6 && { sombraMouse: `0 6px 16px ${comAlfa(tinta, 0.12)}` }),
      },
    }),
    // O sublinhado do mapa, na cor do título: a do texto do mapa sumiria com ele na página escura da pessoa.
    ...(semCaixa && S.line.mode !== 'branch' && { sinal: { ...base.sinal, ...sublinhado(misturar(folha, tinta, 0.75), Math.max(1, Math.min(3, S.box.border))) } }),
    dados: {
      fonte: 'inter', tamanho: 12, cor: misturar(S.text.muted, S.text.color, 0.15),
      etiqueta: misturar(folha, tinta, 0.06), etiquetaTexto: misturar(folha, tinta, 0.8),
      circulo: misturar(folha, tinta, 0.18), circuloTexto: tinta, // cinza claro, como no mapa: em preto pesava mais que o título
      botao: tinta, botaoTexto: folha, // sem os dois, o "Adicionar" seguiria o círculo
    },
    lista: {
      ...(leve && { fundo: folha, borda: legivel(misturar(papel, tinta, 0.1), [papel], 1.25), fundoMouse: misturar(folha, tinta, 0.04) }),
      imagem: `${noVao},${noCelular}`, regua: noVao,
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c9.js']);
__m['lib/quadro-por-estilo/c10.js'] = {};
(function(exports){
// Shōnen, no quadro (da Comunidade, sobre Mangá / HQ): a retícula de impressão dentro da coluna, na cor da faixa. O balão, a letra e a linha
// preta vêm da fórmula. Sem a pílula e o amarelo do Mangá e sem a sombra dura do Brutalista.
const { distancia, legivel, misturar, regua, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

// Os pontos nascem no canto de baixo, à direita, e diminuem na diagonal até sumir, como na impressão: a cor é uma só, e o tamanho é que faz o claro.
// Cada diagonal é um traço de pontos do mesmo tamanho. As medidas são em px e se contam do canto, em coluna de qualquer altura:
//   passo    de um ponto ao outro, na horizontal (a malha fica a 45 graus);   raio   o do maior ponto, o do canto
//   menor    o diâmetro abaixo do qual o ponto não sai;   alcance  até onde eles vão. O texto do pé da coluna (280 px) acaba perto de 127, e com 150 os pontos somem em 130
const pontos = (id, passo, raio, alcance, menor = 0) => {
  let tracos = '';
  for (let soma = passo / 2; soma < alcance; soma += passo) {
    const [a, b] = [passo / 4, soma - passo / 4];
    const largo = 2 * raio * (1 - soma / alcance) ** 0.7;
    if (largo >= menor) tracos += `<path d="M${-a} ${-b}L${-b - 0.1} ${-a + 0.1}" stroke-width="${largo.toFixed(2)}"/>`;
  }
  return `<g id="${id}" stroke-dasharray="0 ${(passo / Math.SQRT2).toFixed(4)}">${tracos}</g>`;
};
// Dentro do recorte, nada sobe ao cabeçalho. A recolhida (44 px) fica lisa: ali o nome ocupa a coluna inteira. A prévia do painel, que tem uns
// 90 px antes de reduzida a 40%, usa pontos maiores e mais juntos do canto: os da coluna virariam uma névoa.
// A coluna vazia do celular (138 px, sem "+ Adicionar cartão") empurra a retícula para o canto, senão ela encosta em "Nenhum cartão ainda".
// Na coluna sem cartões, a caixa tracejada tapa os pontos, como um cartão taparia: `papel` é o fundo da coluna, e `raio`, o canto da caixa. Ela só existe
// nas alturas dessa coluna, a do computador e a do celular: nas outras, um cartão baixo deixaria à mostra um pedaço sem pontos.
const reticula = (cor, papel, raio) => `url("data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg">'
  + '<style>#p{display:none}@media(max-height:150px){#c{transform:translate(20px,20px)}}@media(max-width:150px){#c{display:none}#p{display:inline}}@media(max-width:60px){#p{display:none}}'
  + '#v{display:none;width:calc(100% - 18px)}@media(min-width:150px) and (min-height:163px) and (max-height:172px),(min-width:150px) and (min-height:130px) and (max-height:142px){#v{display:inline}}</style>'
  + `<svg y="50" width="100%" height="100%"><g transform="translate(0 -50)"><svg x="100%" y="100%" overflow="visible"><g fill="none" stroke="${cor}" stroke-linecap="round">`
  + `${pontos('c', 10, 2.9, 150)}${pontos('p', 14, 4.6, 98)}</g></svg></g></svg><rect id="v" x="9" y="56" height="64" rx="${raio}" fill="${papel}"/></svg>`)}")`;
// Na Lista, a mesma malha uma vez só, apoiada na ponta direita da régua: cinco fileiras inteiras, sem os pontos de menos de 1,8 px, que em tela comum
// viram poeira. Em cada linha, ela parecia sujeira. Mais larga, encosta em "Mapa" na janela de 901 px.
const canto = (cor) => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg"><svg x="100%" y="100%" overflow="visible"><g fill="none" stroke="${cor}" stroke-linecap="round">${pontos('c', 10, 3.1, 66, 1.8)}</g></svg></svg>`)}") right 14px bottom 2px/64px 25px no-repeat`;
// A cor clareia até ficar a `alvo` do papel, para o olho.
const clarear = (cor, papel, alvo) => {
  let parte = 0.1;
  while (parte < 1 && distancia(misturar(papel, cor, parte), papel) < alvo) parte += 0.02;
  return misturar(papel, cor, Math.min(1, parte));
};

const receita = ({ S, faixa, base }) => {
  const { fundo, padrao, tamanho } = base.coluna;
  const { borda, espessura, sombra, sombraMouse, raio, contorno } = base.cartao;
  // A mesma força em toda cor: cada faixa clareia até ficar à mesma distância do papel, para o olho. Pelo contraste, o amarelo pesaria mais.
  // A faixa sem cor vai mais longe: na distância das outras, o cinza dela se confunde com o pontilhado do fundo da página.
  const cor = faixa || S.text.color;
  const tinta = clarear(cor, fundo, viveza(cor) < 0.04 ? 0.32 : 0.24);
  const traco = legivel(borda, [base.area.fundo], 3);
  // O acento da maiúscula sobe acima da linha: com menos que isto, o da quarta linha do título aparece embaixo da terceira. Em px inteiros.
  const corpo = Math.round(base.titulo.tamanho * 2) / 2;
  return {
    // O degradê vazio na frente faz a prévia do painel reduzir a retícula a 40%, junto com a coluna.
    coluna: {
      padrao: `linear-gradient(transparent 0 0),${reticula(tinta, fundo, contorno ? 10 : raio)}${padrao === 'none' ? '' : `,${padrao}`}`,
      tamanho: `auto,100% 100%${padrao === 'none' ? '' : `,${tamanho}`}`,
    },
    nome: { tamanho: Math.min(28, base.nome.tamanho * 1.25), espaco: '.03em' }, // 20 px, contra 16 do título do cartão
    titulo: { altura: S.text.font === 'bangers' ? (corpo === 16 ? 25 : Math.ceil(corpo * 1.6)) / corpo : base.titulo.altura, espaco: S.text.font === 'bangers' ? '.03em' : 'normal' }, // a letra pesada e inclinada pede o respiro que o mapa lhe dá
    // Com o mouse, o balão se enche da cor da retícula, mais clara, e a caneta engrossa 1 px, no rabicho também: com 2, a ponta dele sai cortada.
    cartao: { fundoMouse: clarear(cor, base.cartao.fundo, 0.08), sombraMouse: sombra === 'none' && espessura ? `0 0 0 1px ${legivel(borda, [fundo], 3)}` : sombraMouse },
    lista: { regua: `${canto(clarear(traco, base.area.fundo, 0.32))},${regua(traco, 2)}` },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c10.js']);
__m['lib/quadro-por-estilo/c11.js'] = {};
(function(exports){
// Planta baixa, no quadro (da Comunidade, sobre Blueprint). A marca é a cota do arquiteto: embaixo do nome da coluna, uma linha com seta nas
// duas pontas e um risquinho em pé em cada extremo, na largura exata dos cartões; na Lista, embaixo dos nomes, na largura das linhas. O resto é
// um papel só: a coluna e o cartão têm a cor da folha, e quem os desenha é o traço.
const { avivar, comAlfa, contraste, distancia, ler, legivel, misturar, sobre, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, base }) => {
  const papel = base.area.fundo;
  const tinta = sobre(S.text.color, papel); // a cor do texto em cima da folha

  // Num papel claro (ajuste da pessoa), o texto branco do mapa some e o azul translúcido da caixa vira cinza: aí o azul fica cheio.
  const some = contraste(tinta, papel) < 3;
  const comCaixa = ['solid', 'balloon', 'outline'].includes(S.box.fill) && S.box.bgColor !== 'branch' && ler(S.box.bgColor)?.[3] > 0;
  const [naFolha, cheia] = [sobre(S.box.bgColor, papel), sobre(comAlfa(S.box.bgColor, 1), papel)];
  const naCheia = sobre(S.text.color, cheia);
  const encher = comCaixa && some && contraste(naCheia, cheia) >= 4.5;
  const caixa = !comCaixa ? base.cartao.fundo : encher ? cheia : naFolha;
  const texto = encher ? naCheia : base.titulo.cor; // a letra dentro do cartão: a da base já vem escurecida para o cinza

  // Os dados e o que se escreve na coluna: um passo atrás do texto. O secundário que a pessoa puser vence, com a claridade que o deixa legível.
  const deFabrica = S.text.muted === 'rgba(255,255,255,.6)';
  const recuado = (fundo, letra, parte) => (deFabrica ? misturar(fundo, letra, parte) : legivel(sobre(S.text.muted, fundo), [fundo], 4.7));

  // A caneta que risca a coluna: a cor do texto ou, onde ele some, a da caixa. O contorno da coluna fica a meia força, abaixo do dos cartões.
  const caneta = legivel(some ? caixa : tinta, [papel], 3);
  let contorno = misturar(papel, caneta, 0.5);
  for (let p = 0.55; p <= 1 && contraste(contorno, papel) < 2.5; p += 0.05) contorno = misturar(papel, caneta, p); // em papel de cor média

  // A cota tem a cor, a grossura, o tracejado e a ponta da linha do mapa. A cor que não aparece ali se aviva sem mudar de tom; a que não tem
  // tom (o branco de fábrica num papel claro) dá lugar à caneta.
  const daLinha = base.cabecalho.linha;
  const corEm = (chao) => (contraste(daLinha, chao) >= 3 ? daLinha : viveza(daLinha) >= 0.04 ? avivar(daLinha, [chao], 3) : legivel(caneta, [chao], 3));
  const e = Math.max(1, Math.round(base.cabecalho.espessura)); // em px inteiro, nítida também em tela comum
  const [comprida, alta] = [Math.min(8, 6 + e), 8 + e]; // o tamanho da ponta e do risquinho; mais comprida, na coluna recolhida só sobrariam as pontas
  const pontas = { arrow: `M${e} ${alta / 2} ${e + comprida} ${alta / 2 - 2 - e}v${4 + 2 * e}Z`, dot: `M${e} ${alta / 2}a${2 + e / 2} ${2 + e / 2} 0 1 1 ${4 + e} 0a${2 + e / 2} ${2 + e / 2} 0 1 1 ${-4 - e} 0Z` };
  const cota = (margem, chao) => {
    const cor = corEm(chao); const largura = e + comprida;
    const extremo = (lado, vira) => `url("data:image/svg+xml,${encodeURIComponent(
      `<svg xmlns="http://www.w3.org/2000/svg" width="${largura}" height="${alta}"><path${vira} d="M0 0h${e}v${alta}H0Z${pontas[S.line.tip] || ''}" fill="${cor}"/></svg>`,
    )}") ${lado} ${margem}px bottom 0/${largura}px no-repeat`; // uma medida só: com duas, a prévia trataria a cota como desenho de largura fixa
    // Tracejada, a linha corre só entre as pontas, que continuam inteiras.
    const [traco, recuo] = S.line.dash ? [`repeating-linear-gradient(90deg,${cor} 0 6px,transparent 6px 10px)`, margem + (pontas[S.line.tip] ? largura : e + 4)] : [`linear-gradient(${cor} 0 0)`, margem];
    return `${extremo('left', '')},${extremo('right', ` transform="matrix(-1 0 0 1 ${largura} 0)"`)},${traco} center bottom 4px/calc(100% - ${2 * recuo}px) ${e}px no-repeat`;
  };

  // Um fio fecha a faixa de cor por baixo, igual ao que a fecha por cima: assim o azul e o roxo se destacam do papel azul.
  const fecho = `linear-gradient(transparent 4px,${contorno} 4px 5px,transparent 5px)`;
  const textura = base.coluna.padrao !== 'none'; // a do papel que a pessoa escolher continua na coluna

  // A malha do mapa, com as linhas em pé em outro ponto: nas de fábrica, as fortes encostariam na borda das colunas.
  const forte = S.bg.patternColor;
  const fina = 'rgba(255,255,255,.05)';
  const emPe = (cor, x) => `linear-gradient(90deg,transparent ${x}px,${cor} ${x}px ${x + 1}px,transparent ${x + 1}px)`;
  const deitada = (cor) => `linear-gradient(${cor} 1px,transparent 1px)`;
  const malha = [deitada(forte), emPe(forte, 30), deitada(fina), emPe(fina, 10)].join();

  // Com o mouse, o cartão vai para longe da letra; onde não há mais para onde ir (caixa quase preta), vai um pouco para perto dela.
  const longe = misturar(caixa, contraste(texto, '#000000') > contraste(texto, '#ffffff') ? '#000000' : '#ffffff', 0.2);
  const fundoMouse = distancia(longe, caixa) >= 0.03 ? longe : misturar(caixa, texto, 0.1);

  // A ideia central de cor viva enche o cabeçalho; a que mal se distingue do papel a base não pinta.
  const cab = base.cabecalho.fundo; const chaoDoNome = cab && distancia(cab, papel) > 0.02 ? cab : papel;

  return {
    ...(S.bg.pattern === 'blueprint' && { area: { padrao: malha } }), // na ordem e no tamanho das quatro camadas do mapa
    coluna: {
      fundo: papel, borda: contorno, sombra: `0 -1px 0 0 ${contorno}`, ...((!some || !deFabrica) && { secundario: recuado(papel, tinta, 0.7) }),
      padrao: textura ? `${fecho},${base.coluna.padrao}` : fecho, tamanho: textura ? `auto,${base.coluna.tamanho}` : 'auto',
    },
    // A divisória da base some, com a ponta dela; o valor acompanha a grossura da pessoa para não voltar quando ela a muda.
    cabecalho: { espessura: S.line.width / 1e4, sinal: { imagem: cota(9, chaoDoNome) } },
    nome: { tamanho: Math.max(base.nome.tamanho + 1.5, Math.min(18, base.titulo.tamanho + 1)) }, // 14 px; com a letra maior da pessoa, continua acima do título
    cartao: { ...(comCaixa && { fundo: caixa }), fundoMouse, sombraMouse: 'none' },
    titulo: { peso: S.text.weight, ...(encher && { cor: texto }) },
    // O círculo um passo atrás do branco, que é do título e do botão "Adicionar".
    dados: { fonte: 'jet', cor: recuado(caixa, texto, 0.74), etiquetaTexto: misturar(caixa, texto, 0.88), circulo: misturar(caixa, texto, 0.8), circuloTexto: caixa, botao: caneta, botaoTexto: some ? texto : caixa },
    // Na Lista, a margem -1 cobre a borda transparente do cabeçalho, e o canto reto deixa inteiros os risquinhos. Onze contornos inteiros chamariam mais que os títulos. No papel claro, a linha tem o azul cheio do cartão.
    lista: { ...(comCaixa && { borda: misturar(caixa, base.cartao.borda, 0.5), ...(encher && { fundo: caixa }) }), cabecalhoRaio: 0, regua: cota(-1, papel) },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c11.js']);
__m['lib/quadro-por-estilo/c12.js'] = {};
(function(exports){
// Giz colorido, no quadro (da Comunidade, sobre Quadro negro). A marca é o contorno contínuo de giz da cor do galho: miolo cheio e pó só na
// beira, sobre cartão liso. Embaixo do nome da coluna, o mesmo giz na cor da ideia central, branco de fábrica, como o traço dela no mapa.
const { avivar, contraste, distancia, legivel, misturar } = __m['lib/quadro-por-estilo/pecas.js'];

const uri = (l, a, miolo) => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" ${l}${a}>${miolo}</svg>`)}")`;

// O pó: a beira do traço esfumada e vezes o grão. Perto do miolo ele fecha, longe rareia, e fora do traço não há nenhum.
const po = (cor, area) => `<filter id="g" ${area} color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".6" numOctaves="2" seed="7" result="n"/><feGaussianBlur in="SourceAlpha" stdDeviation="1" result="b"/><feComposite in="b" in2="n" operator="arithmetic" k1="1"/><feComponentTransfer result="p"><feFuncA type="linear" slope="5" intercept="-1.1"/></feComponentTransfer><feFlood flood-color="${cor}" flood-opacity=".6"/><feComposite in2="p" operator="in"/></filter>`;
const PO = 1.5; // quanto o traço que vira pó é mais largo que o miolo

// O contorno do cartão, numa camada que começa 3 px para fora da borda de dentro. Sem `viewBox`, para o grão não esticar com o cartão.
// `solto` desenha também o miolo: é o cartão que não tem borda própria.
const contorno = (cor, px, raio, solto) => {
  const m = solto ? 3 + px / 2 : 3 - px / 2;
  const ret = (w, mais) => `<rect x="${m}" y="${m}" rx="${raio - px / 2}" style="width:calc(100% - ${2 * m}px);height:calc(100% - ${2 * m}px)" fill="none" stroke="${cor}" stroke-width="${w}"${mais}/>`;
  return `${uri('width="100%" ', 'height="100%"', `${po(cor, 'x="-2%" y="-10%" width="104%" height="120%"')}${ret(px + PO, ' filter="url(#g)"')}${solto ? ret(px, '') : ''}`)} 0 0/100% 100% no-repeat`;
};

// O traço embaixo dos nomes, de `x0` a `x`, com o tracejado e a ponta que a pessoa puser na linha do mapa. O tracejado tem um número inteiro de
// traços: começa e acaba num cheio. Na coluna recolhida a imagem se espreme em 30 px: ali são dois traços, e a ponta, que viraria um risquinho em pé, sai.
const PONTAS = { dot: (x, y, px) => `M${x - 1.5} ${y}h.01`, arrow: (x, y) => `M${x - 6} ${y - 2.8}L${x} ${y}L${x - 6} ${y + 2.2}` };
const risco = (cor, px, { dash, tip }, l, x0, meio, [x, y], lugar) => {
  const [cheio, folga, todo] = [5 + 2 * px, 4 + 1.5 * px, x - x0];
  const n = Math.max(2, Math.round((todo + folga) / (cheio + folga)));
  const vao = ((4 + px / 2) * l) / 30; // o da recolhida, na medida da imagem aberta
  const estreita = `<style>@media(max-width:60px){.t{stroke-dasharray:${dash ? `${(todo - vao) / 2} ${vao}` : 'none'}}.p{display:none}}</style>`;
  const pena = (w, mais) => `<g fill="none" stroke="${cor}" stroke-linecap="round" stroke-linejoin="round"${mais}><path class="t" d="M${x0} ${meio} ${x} ${y}" stroke-width="${w}"${dash ? ` stroke-dasharray="${cheio} ${(todo - n * cheio) / (n - 1)}"` : ''}/>${PONTAS[tip] ? `<path class="p" d="${PONTAS[tip](x, y, px)}" stroke-width="${tip === 'dot' ? w + 2.5 : w}"/>` : ''}</g>`;
  return `${uri(`width="${l}" height="8" `, `viewBox="0 0 ${l} 8" preserveAspectRatio="none"`, `${dash || PONTAS[tip] ? estreita : ''}${po(cor, `filterUnits="userSpaceOnUse" x="0" y="0" width="${l}" height="8"`)}${pena(px + PO, ' filter="url(#g)"')}${pena(px, '')}`)} ${lugar} 8px no-repeat`;
};

const DE_MAO = ['caveat', 'kalam', 'patrick', 'amatic', 'marker', 'quill'];

const receita = ({ S, cor, base }) => {
  const giz = S.text.color;
  const semCaixa = S.box.fill === 'none';
  const cartao = semCaixa ? misturar(base.area.fundo, giz, 0.03) : base.cartao.fundo;
  const chao = base.cabecalho.fundo || base.coluna.fundo;
  // No fundo ou no cartão claro que a pessoa puser, o giz some: título, nome e traço viram carvão, e não o cinza no limite da leitura.
  const carvao = (c, fundo) => (contraste(c, fundo) < 3 ? legivel(c, [fundo], 8) : null);
  const tinta = carvao(giz, cartao);
  const tintaDoNome = carvao(S.root.fg, chao);

  // A cor do galho inteira; se as linhas do mapa deixam de ser por galho, a cor delas. No fundo claro, aviva em vez de virar terra.
  const doMapa = S.line.mode === 'branch' ? cor : base.cabecalho.linha;
  // O cartão que já se destaca da coluna pela própria cor só pede o giz visível contra ela.
  const traco = avivar(doMapa, contraste(cartao, base.coluna.fundo) >= 3 ? [base.coluna.fundo] : [base.coluna.fundo, cartao], 3);
  const grossura = base.cabecalho.espessura; // a da linha do mapa: 2 px de fábrica
  const miolo = Math.max(1, grossura * 0.75);
  const raio = Math.min(22, Math.max(9, S.box.radius || 12));

  // A caixa que a pessoa escolheu fica como é, com a borda dela, e o giz a contorna. A que tem desenho próprio (balão, rabisco,
  // marca-texto) ou borda tracejada dispensa o giz: contínuo, o pó taparia os vãos.
  const lisa = ['solid', 'outline'].includes(S.box.fill);
  const comBorda = S.box.border > 0; // a dela, e não o fio que a base põe no cartão da cor da coluna
  const giza = semCaixa ? (['dashed', 'dotted'].includes(base.cartao.traco) ? null : contorno(traco, miolo, raio)) : !lisa ? null
    : !comBorda ? contorno(traco, miolo, raio, true) : base.cartao.traco === 'solid' ? contorno(base.cartao.borda, base.cartao.espessura, raio) : null;

  // Com o mouse, o cartão vai para longe da letra: mais claro, o vermelho do atraso deixaria de se ler. Sem para onde ir, vai um pouco para perto dela.
  const letra = tinta || base.titulo.cor;
  const longe = misturar(cartao, contraste(letra, '#000000') > contraste(letra, '#ffffff') ? '#000000' : '#ffffff', 0.15);
  const fundoMouse = distancia(longe, cartao) >= 0.03 ? longe : misturar(cartao, letra, 0.1);

  // A Caveat tem as minúsculas baixas: pede mais corpo que as outras letras. Trocada a letra, valem as medidas da nova. No nome, 22 px: com
  // 24, "Aguardando aprovação" já se cortava ao lado do aviso de limite.
  const nomeCaveat = base.nome.fonte === 'caveat';
  const tituloCaveat = base.titulo.fonte === 'caveat';
  // No tamanho em que a tela o mostra (até 28, de meio em meio px), a linha cai em px inteiro. Com menos de 1,25, sem a Caveat, o acento da
  // quarta linha aparecia embaixo da terceira.
  const corpo = Math.min(28, Math.round((base.titulo.tamanho * 20) / 9) / 2);
  const doNome = tintaDoNome || S.root.fg; // o traço muda de cor onde o nome muda: 4,5:1, e não 3:1
  return {
    coluna: { padrao: 'none', ...(tintaDoNome && !base.cabecalho.fundo && { texto: tintaDoNome }) },
    cabecalho: {
      ...(tintaDoNome && { texto: tintaDoNome }),
      espessura: S.line.width / 1000, // some da tela, mas acompanha a linha da pessoa: quem a desenha é `sinal`
      // De uma beira à outra dos cartões, com 2 px de sobra na imagem para o pó. `bottom 0` é o que faz a base tirá-lo enquanto se escreve o nome, e a 4 px do pé ele cai numa linha só de
      // pontos da tela também na prévia do painel, que o reduz a 40%: um pouco mais acima ou abaixo, sairia pontilhado.
      sinal: { imagem: risco(legivel(doNome, [chao], 4.5), grossura, S.line, 266, 2 + grossura / 2, '4.5C42 4 86 4.5 134 4.2S218 4', [264 - grossura / 2, 4.4], 'center bottom 0px/calc(100% - 14px)') },
    },
    nome: nomeCaveat ? { tamanho: (base.nome.tamanho * 11) / 9 } : {},
    cartao: { raio, fundoMouse, ...(semCaixa && { fundo: cartao, borda: traco, espessura: miolo }) },
    titulo: { ...(tinta && { cor: tinta }), ...(tituloCaveat && { tamanho: corpo, altura: Math.ceil(corpo * 1.25) / corpo }) },
    dados: { cor: misturar(letra, cartao, 0.18), ...(DE_MAO.includes(S.text.font) && { fonte: 'patrick', tamanho: 13 }) },
    lista: {
      ...(semCaixa && { fundo: cartao, borda: misturar(traco, cartao, 0.15) }),
      // Começa onde começa "Título".
      regua: risco(legivel(doNome, [base.area.fundo], 4.5), grossura * 0.75, S.line, 1372, grossura * 0.375, '4.8C180 3.6 360 5.4 620 4.4S1080 3.6', [1372 - grossura * 0.375, 4.6], '50% 100%/calc(100% - 28px)'),
    },
    // Sem giz no cartão sem caixa, o sinal vazio mantém o cartão liso: sem ele, a base poria a malha do Quadro negro atrás do texto.
    ...(giza ? { sinal: { depois: { margem: '-3px', fundo: giza, alterna: true } } } : semCaixa && { sinal: {} }),
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c12.js']);
__m['lib/quadro-por-estilo/c13.js'] = {};
(function(exports){
// Aquarela de domingo, no quadro (da Comunidade, sobre Aquarela). A marca é a folha branca molhada no alto: a tinta da coluna desce em gotas de
// alturas diferentes e some no branco antes do pé. O canto é o da folha cortada, igual nos quatro lados, e sob o nome da coluna não há nada:
// a mancha inteira, o contorno torto e a pincelada são da Aquarela. Na Lista, a mesma água, na linha inteira.
const { claridade, comAlfa, contraste, distancia, legivel, misturar, tom, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

// A água é uma camada por gota, que guarda a cor até perto da ponta e acaba numa beira macia. A altura vai no tamanho do fundo, e não dentro do
// degradê, onde o navegador não aceita `min()` com %; o limite em % guarda o branco do pé também no cartão de uma linha. Posição e largura
// (para cada lado) em número são %; em texto, entram como estão.
const PARADAS = [[1, 0], [0.75, 55], [0.55, 78], [0.58, 88], [0, 100]];
const medida = (v) => (typeof v === 'number' ? `${v}%` : v);
const gota = (tinta, x, largura, altura, forca) => `radial-gradient(${medida(largura)} 100% at ${medida(x)} 0,${PARADAS.map(([f, onde]) => `${comAlfa(tinta, forca * f)} ${onde}%`).join()}) 0 0/100% ${altura} no-repeat border-box`;
const banho = (tinta, altura, forca) => `linear-gradient(${comAlfa(tinta, forca)},${comAlfa(tinta, 0)}) 0 0/100% ${altura} no-repeat border-box`;

const receita = ({ S, cor, base }) => {
  const mesa = base.area.fundo;
  const noite = contraste(mesa, '#ffffff') > contraste(mesa, '#18181b'); // a pessoa pôs um fundo escuro
  const branca = misturar(mesa, '#ffffff', claridade(mesa) > 0.9 ? 0.92 : 0.98);
  // A folha é branca também na página escura, como a letra escura do estilo pede. Só com letra clara em página escura ela vira papel escuro.
  const letraClara = noite && contraste(S.text.color, branca) < 3;
  let folha = branca;
  if (letraClara) { folha = misturar(mesa, S.text.color, 0.08); for (let i = 0; i < 40 && contraste(S.text.color, folha) < 9; i++) folha = tom(folha, -0.02); }
  const letra = legivel(S.text.color, [folha], 4.7);

  // A paleta que a pessoa escolher pode ser forte demais para a letra: a tinta dilui até ela se ler. Sob letra clara, escurece.
  const alvo = Math.min(letraClara ? 7 : 5.5, contraste(letra, folha) * 0.8);
  let tinta = cor;
  const apaga = () => contraste(letra, tinta) < alvo || claridade(tinta) > claridade(letra) === letraClara; // ou fica do outro lado da letra, longe da folha
  for (let i = 0; i < 40 && apaga(); i++) tinta = letraClara ? tom(tinta, -0.02) : misturar(tinta, folha, 0.1);

  // O creme realça o branco da folha. Em página branca a coluna da fórmula é branca, e o pé da folha se perderia nela. Em página de cor
  // viva, vale a da fórmula: noutro tom, a letra que a pessoa der à ideia central deixaria de aparecer no nome.
  const coluna = distancia(base.coluna.fundo, folha) < 0.035 ? misturar(mesa, S.text.color, 0.055) : viveza(mesa) < 0.05 ? tom(base.coluna.fundo, 0.003, 1.3) : base.coluna.fundo;
  // A linha do mapa como o estilo a traz não tem lugar no quadro. A que a pessoa mudar aparece sob o nome, como a fórmula faz.
  const { mode, color, width, dash, tip } = S.line;
  const semRisco = mode === 'mono' && color === 'rgba(70, 60, 50, .55)' && width === 1.4 && !dash && tip === 'none';

  const comum = {
    ...(!noite && { coluna: { fundo: coluna } }),
    ...(semRisco && { cabecalho: { espessura: 0 } }),
    nome: { tamanho: (base.nome.tamanho * 17) / 14 },
    dados: {
      fonte: 'lora', tamanho: 12, // a letra dos dados do mapa
      circulo: letraClara ? misturar(cor, S.text.color, 0.3) : tom(tinta, Math.max(-0.42, 0.3 - claridade(tinta))), circuloTexto: letraClara ? folha : '#ffffff',
      ...((!noite || letraClara) && { botao: S.text.color, botaoTexto: folha }),
    },
  };
  const etiqueta = letraClara ? comAlfa(tom(tinta, 0.3), 0.3) : comAlfa(tom(tinta, -0.2, 1.4), 0.17);
  if (S.box.fill !== 'watercolor') {
    // A pessoa trocou a caixa: o cartão é o dela, sem a água. No que é só papel claro, a tinta da coluna fica na etiqueta e vem com o mouse.
    // No balão sem contorno só a sombra muda: o rabicho não acompanha o fundo do mouse.
    const papel = base.cartao.fundo; const semMouse = S.box.fill === 'balloon' && !base.cartao.espessura;
    return claridade(papel) > 0.94 && viveza(papel) < 0.03 && !letraClara ? { ...comum, cartao: { fundoMouse: semMouse ? papel : misturar(papel, tinta, 0.2) }, dados: { ...comum.dados, etiqueta } } : comum;
  }

  return {
    ...comum,
    cartao: {
      fundo: folha, raio: 12, espessura: 0,
      fundoMouse: misturar(folha, tinta, 0.28), // com o mouse, a tinta chega ao pé
      sombraMouse: `0 4px 12px ${noite ? 'rgba(0,0,0,.4)' : comAlfa(S.text.color, 0.18)}`,
    },
    titulo: { cor: letra },
    dados: { ...comum.dados, etiqueta },
    lista: {
      fundo: folha, borda: misturar(noite ? folha : mesa, letra, 0.14), tinta: misturar(folha, tinta, 0.8), fundoMouse: misturar(folha, tinta, 0.28),
      // Em px: numa linha larga, a gota em % viraria uma faixa reta. No celular ficam três, mais juntas, e a borda ainda ondula.
      imagem: [
        gota(tinta, '90px', '140px', '90%', 0.6), gota(tinta, '320px', '110px', '56%', 0.5), gota(tinta, '560px', '150px', '80%', 0.55),
        gota(tinta, 'calc(100% - 520px)', '130px', '56%', 0.5), gota(tinta, 'calc(100% - 90px)', '140px', '84%', 0.55), banho(tinta, '60%', 0.4),
      ].join(),
    },
    sinal: {
      // Em `depois`, e não em `antes`: é a camada que perde a força sozinha no concluído, em página clara e escura.
      depois: {
        margem: '0', raio: 'var(--q-contorno)', alterna: true,
        fundo: [gota(tinta, 16, 36, 'min(100px,94%)', 0.8), gota(tinta, 56, 24, 'min(50px,66%)', 0.7), gota(tinta, 90, 28, 'min(74px,84%)', 0.75), banho(tinta, 'min(34px,60%)', 0.55)].join(),
      },
      tintas: [tinta],
      previa: { imagem: [gota(tinta, 22, 40, '92%', 1), gota(tinta, 86, 32, '72%', 1), banho(tinta, '45%', 1)].join() },
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c13.js']);
__m['lib/quadro-por-estilo/c14.js'] = {};
(function(exports){
// Semana zen, no quadro (da Comunidade, sobre Pastel suave). A marca é a fileira de pontos redondos embaixo do nome da coluna, os mesmos da
// página do mapa, que é de agenda. O nome vai na letra do mapa, sem negrito, sobre uma coluna de areia lisa: quem o destaca é o tamanho.
const { avivar, claridade, comAlfa, contraste, distancia, legivel, misturar, sobre, tom, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

const MIUDAS = ['geist', 'inter', 'grotesk', 'work', 'nunito', 'mono', 'jet', 'serif', 'lora', 'patrick']; // as que se leem miúdas, nos dados
const escala = (agora, deFabrica) => Math.min(1.5, Math.max(0.8, agora / deFabrica));

/**
 * A fileira, no tamanho da linha do mapa. De fábrica, pontos de 3 px, um a cada 10: com 2 px, em tela comum, o ponto vira um quadradinho, e a
 * fileira, um tracejado. Tudo cai em pixel inteiro, e por isso os pontos saem iguais, também na prévia, que encolhe para 40%.
 */
function fileira(S) {
  const lado = Math.min(6, Math.max(2, Math.round((S.line.width * 3) / 2.5)));
  const passo = lado > 4 || S.line.dash ? 13 : 10; // nos 260 px da coluna cabem 26 ou 20 inteiros
  const antes = Math.floor((passo - lado) / 2);
  const ponto = (c) => `radial-gradient(circle at ${antes + lado / 2}px 50%,${c} ${lado / 2 - 0.4}px,transparent ${lado / 2 + 0.1}px)`;
  const traco = (c) => `linear-gradient(90deg,transparent 3px,${c} 3px 10px,transparent 10px)`;
  return S.line.dash ? { alto: Math.max(2, lado - 1), passo, antes: 3, sobra: 3, de: traco } : { alto: lado, passo, antes, sobra: passo - lado - antes, de: ponto };
}
/** A ponta que a pessoa pôs na linha do mapa, no lugar do último ponto. */
const PONTAS = {
  dot: (c) => `radial-gradient(circle closest-side,${c} 85%,transparent)`,
  arrow: (c) => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><path d="M0 0 8 4 0 8Z" fill="${c}"/></svg>`)}")`,
};

const receita = ({ S, base }) => {
  const pagina = base.area.fundo; const cartao = base.cartao.fundo;
  const paginaClara = contraste(pagina, '#18181b') > contraste(pagina, '#ffffff');
  const tinta = sobre(S.text.color, pagina); const letraEscura = claridade(tinta) < 0.6;
  const areia = paginaClara ? tom(pagina, -0.03, viveza(pagina) < 0.05 ? 1.5 : 1.3) : base.coluna.fundo;
  const naAreia = legivel(tinta, [areia], 4.5);

  const f = fileira(S);
  const bloco = base.cabecalho.fundo; // a ideia central de cor viva que a pessoa pôs enche o cabeçalho
  // Com galhos coloridos, a fileira é da cor dos pontos da página, no tom que se vê na coluna. No cabeçalho cheio, ou se a malha some na página,
  // ela sai da letra. Se a linha tem uma cor só, ela é dessa cor.
  const malha = S.bg.patternColor ? sobre(S.bg.patternColor, pagina) : pagina;
  const daMalha = distancia(malha, pagina) >= 0.02 && tom(malha, 0, paginaClara && viveza(malha) < 0.05 ? 1.6 : 1);
  const corDosPontos = (chao, letra) => {
    if (S.line.mode !== 'branch') return legivel(sobre(base.cabecalho.linha, chao), [chao], 3.1);
    return daMalha && chao !== bloco ? avivar(daMalha, [chao], 3.1) : legivel(misturar(chao, letra, paginaClara ? 0.55 : 0.7), [chao], 3.1);
  };
  const pontos = corDosPontos(bloco || areia, bloco ? base.cabecalho.texto : naAreia);
  const ponta = PONTAS[S.line.tip]?.(pontos);
  const pe = bloco ? 4 : 0; // no cabeçalho cheio, a fileira sobe da beira
  // Começa embaixo da primeira letra do nome, a 21 px da beira, e só tem pontos inteiros. A prévia tem 90 px de largura: lá vale a segunda medida.
  const recuo = (px, naPrevia) => `min(${px}px,${(naPrevia / 0.9).toFixed(1)}%)`;
  const esquerda = 21 - f.antes;
  const direita = 280 - esquerda - f.passo * Math.floor((238 - (ponta ? 13 : 0) + f.antes + f.sobra) / f.passo);
  // Na Lista, do começo ao fim do texto. A página cobre o que sobra dos lados, sem partir o último ponto.
  const [inicio, fim] = [14 - f.antes, 14 - f.sobra];
  const cobre = (lugar, largura) => `linear-gradient(${pagina} 0 0) ${lugar} 100%/${largura} ${f.alto}px no-repeat`;

  const outraLetra = S.root.font !== 'nunito'; // a pessoa escolheu a da ideia central: o nome vai com ela
  const cheio = S.box.fill === 'solid' && !base.cartao.espessura; // com outra caixa, o cartão e a Lista são os dela
  const colorido = viveza(cartao) > 0.04;
  const naLinha = (parte) => misturar(misturar(pagina, '#ffffff', 0.6), cartao, parte);
  return {
    coluna: { fundo: areia, borda: misturar(areia, naAreia, paginaClara ? 0.14 : 0.2) },
    cabecalho: {
      espessura: S.line.width / 1000, // sem divisória: quem separa é a fileira, que acompanha a grossura da linha
      sinal: {
        ...(ponta && { antes: { margem: `auto ${recuo(direita - f.antes - 8, 10)} ${pe + (f.alto - 8) / 2}px auto`, largura: '8px', altura: '8px', fundo: `${ponta} center/8px 8px no-repeat` } }),
        depois: { margem: `auto ${recuo(direita, ponta ? 10 + f.passo : 10)} ${pe}px ${recuo(esquerda, 10)}`, altura: `${f.alto}px`, fundo: `${f.de(pontos)} 0 0/${f.passo}px ${f.alto}px repeat-x` },
      },
    },
    // 16 px, e não 17: ao lado do aviso de limite cabem 183 px, e "Aguardando aprovação" tem 187 no maior.
    nome: outraLetra ? { tamanho: Math.min(28, (base.nome.tamanho * 8) / 7) }
      : { fonte: S.text.font, peso: 400, tamanho: Math.min(28, (base.titulo.tamanho / escala(S.text.size, 14)) * escala(S.root.size, 17) * (8 / 7)) },
    titulo: { peso: S.text.weight, altura: 1.5 },
    // Parado, a sombra curta do mapa. Com o mouse, ela cresce na cor do cartão, e ele se levanta.
    ...(paginaClara && { cartao: { sombraMouse: `0 4px 12px ${comAlfa(misturar(cartao, '#000000', 0.45), 0.3)}` } }),
    dados: {
      ...(MIUDAS.includes(S.text.font) && { fonte: S.text.font }), ...(S.text.font === 'lora' && { tamanho: 12.5 }),
      cor: legivel(misturar(tinta, cartao, 0.25), [cartao], 4.7), // mais suave que o título, que é da mesma letra
      // A etiqueta é a mesma cor, mais clara; o alerta, quase branco, para não parecer outra etiqueta. Em cartão sem cor ou com letra clara, quem a faz é a fórmula.
      ...(colorido && letraEscura && { etiqueta: misturar(cartao, '#ffffff', 0.5), etiquetaTexto: tinta, alerta: misturar(cartao, '#ffffff', 0.85) }),
    },
    lista: {
      regua: `${cobre('0', `${inicio}px`)},${cobre('100%', `calc(${fim}px + mod(100% - ${inicio + fim}px,${f.passo}px))`)},${f.de(corDosPontos(pagina, legivel(tinta, [pagina], 4.5)))} ${inicio}px 100%/${f.passo}px ${f.alto}px repeat-x`,
      ...(cheio && { borda: 'transparent', ...(paginaClara && letraEscura && colorido && { fundo: naLinha(0.5), fundoMouse: naLinha(0.8) }) }), // com o mouse, mais da própria cor, e não mais escura
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c14.js']);
__m['lib/quadro-por-estilo/c15.js'] = {};
(function(exports){
// Recreio, no quadro (da Comunidade, sobre Mural de cartolina). A marca é o balanço: do galho grosso do mapa saem uma barra, embaixo do nome da
// coluna, e duas cordas que descem dela e seguram cada cartão no de cima. A coluna é creme, sobre o papel pardo.
const { avivar, claridade, comAlfa, contraste, misturar, sobre, tom, viveza } = __m['lib/quadro-por-estilo/pecas.js'];

const receita = ({ S, cor, base }) => {
  const { cartao, titulo } = base;
  // O papel da tirinha "por Ana Souza", no mapa, com um toque da cor de fundo: a coluna acompanha o fundo que a pessoa escolher.
  const mural = base.area.fundo;
  const creme = misturar(misturar(sobre(S.root.bg, mural), '#ffffff', 0.86), mural, 0.03);
  // Na linha de uma cor só, a corda é a cor que a pessoa escolheu. Ela só escurece se sumisse no creme.
  // Na cor do galho, a viveza tem teto: no mapa ele é canetão gasto, e o verde e o laranja cheios pesariam mais que o cartão.
  const corda = avivar(S.line.mode === 'branch' ? tom(cor, -0.18, Math.min(1, 0.12 / viveza(cor))) : sobre(base.cabecalho.linha, creme), [creme], 3.1);
  // A grossura do galho no mapa. Com seta ou bolinha, até 3 px: mais grossa, a barra as esconderia.
  const px = Math.min(S.line.tip === 'none' ? 5 : 3, Math.max(2, Math.round(S.line.width)));
  const solida = S.box.fill === 'solid';
  const cheio = solida && claridade(titulo.cor) < 0.5 && viveza(cartao.fundo) > 0.05;

  // O vão entre dois cartões é de 8 px mais a folga, e a corda o atravessa inteiro. No primeiro, são 8 px até a barra, e o resto fica por trás dela.
  const tabua = S.box.shadow === 'paper';
  const folga = Math.max(tabua ? px : cartao.folga[1], base.sinal.folga?.[1] || 0);
  const alto = 8 + Math.min(px, folga);
  const b = cartao.espessura; // as camadas do cartão se medem por dentro do contorno dele
  const traco = S.line.dash ? `linear-gradient(0deg,${corda} 3px,transparent 3px 6px,${corda} 6px)` : `linear-gradient(${corda} 0 0)`;
  // A largura vem escrita para a base manter as cordas inteiras no concluído e no foco, por baixo do anel.
  // Mais finas que a barra, descem na linha do título e na do círculo, a 12 px da beira. Em canto mais redondo, vão para onde a curva acaba.
  const beira = ['doodle', 'watercolor'].includes(S.box.fill) ? 20 : Math.min(20, Math.max(12, S.box.radius));
  const fio = Math.min(px, 4);
  const cordas = { margem: `${-(alto + b)}px ${beira - b}px calc(100% + ${b}px)`, largura: `calc(100% - ${2 * (beira - b)}px)`, fundo: `${traco} 0 0/${fio}px 100% no-repeat,${traco} 100% 0/${fio}px 100% no-repeat` };
  // Na Lista, o pé da linha é a mesma tábua. Nas outras caixas, mais leves, ele é mais fino.
  const pe = `${S.line.dash ? `repeating-linear-gradient(90deg,${corda} 0 12px,transparent 12px 18px)` : `linear-gradient(${corda} 0 0)`} 0 100%/100% ${solida ? Math.max(2, px - 1) : Math.max(1, px - 2)}px no-repeat border-box`;
  // O cabeçalho da Lista é papel pardo claro, entre o fundo e o creme: em creme, ele parecia mais um cartão. Em fundo escuro fica perto
  // do fundo, com a letra creme: no meio do caminho viraria um cinza de botão desligado.
  const pardo = misturar(mural, creme, claridade(mural) < 0.5 ? 0.16 : 0.45);
  const { antes, imagem, ...resto } = base.sinal; // sem a fita e as listras do Mural

  return {
    coluna: { fundo: creme, padrao: 'none', borda: misturar(creme, S.text.color, 0.16) },
    cabecalho: { fundo: 'transparent', texto: S.root.fg, linha: corda, espessura: px, ponta: S.line.tip },
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 15) / 13) },
    cartao: {
      contorno: '10px', folga: [tabua ? 0 : cartao.folga[0], folga],
      // A espessura da tábua. Ela e as cordas ficam inteiras no concluído: quem clareia é o cartão, e o balanço não muda de cor no meio.
      ...(tabua && { sombra: `0 3px 0 ${corda}`, sombraMouse: `0 5px 0 ${corda},0 10px 14px ${comAlfa(corda, 0.3)}` }),
      ...(cheio && { fundoMouse: tom(cartao.fundo, 0.035, 1.05) }),
    },
    dados: {
      fonte: 'nunito', tamanho: 12.5, cor: misturar(titulo.cor, cartao.fundo, 0.12),
      ...(cheio && { circuloTexto: creme, botaoTexto: creme, alerta: creme, etiqueta: misturar(cartao.fundo, '#fffaf0', 0.62), etiquetaTexto: titulo.cor }),
    },
    // Em outra caixa, o desenho dela fica (o sublinhado, a mancha, o traço de caneta), e as cordas também. No balão, quem liga é o rabicho.
    sinal: { ...resto, ...(!solida && { imagem }), antes: S.box.fill === 'balloon' ? antes : cordas, previa: solida ? { sombra: `0 1px 0 ${corda}` } : resto.previa || {} },
    lista: {
      cabecalho: pardo, cabecalhoTexto: [S.root.fg, S.text.color].find((c) => contraste(c, pardo) >= 4.5) || creme, cabecalhoRaio: Math.min(16, base.cabecalho.raio + 7),
      // A cor de cartão que a pessoa escolhe aparece também na linha.
      ...(S.box.bgColor === 'branch' && { fundo: creme, borda: creme, fundoMouse: misturar(creme, cartao.fundo, 0.3) }),
      imagem: [pe, !solida && (base.sinal.lista || imagem)].filter(Boolean).join(),
    },
  };
};

Object.defineProperty(exports,'receita',{enumerable:true,get:()=>receita});

})(__m['lib/quadro-por-estilo/c15.js']);
__m['lib/quadro-por-estilo/index.js'] = {};
(function(exports){
// A aparência do quadro, um arquivo por estilo. O PIXEL de um estilo mexe só em <id>.js: devolve o que troca, e o resto fica como a
// fórmula (../estilo-quadro.js) fez a partir do estilo do mapa. A função roda uma vez por coluna e recebe:
//   S     o estilo do mapa, já com os ajustes da pessoa. S.box.fill: solid, outline, none, underline, highlight, watercolor, balloon, doodle,
//         wavy ou sketch. S.line: mode (mono, branch, node, fixed), color, width, dash, tip (none, dot, arrow), glow. Mais S.text, S.root e S.palette
//   n     o número da coluna, de 0 em diante;   faixa   a cor que a pessoa deu à coluna, em hex (null na área)
//   faixas  as cores de todas as colunas, em ordem e em hex (faixas[n] é a faixa). null na área e onde elas não são conhecidas. Só para ler.
//         Ex.: const temAmarela = faixas?.some((f) => matiz(f) > 55 && matiz(f) < 115 && viveza(f) > 0.04)
//   cor   a cor da paleta que cabe a esta coluna: a mais parecida com a faixa, sem repetir entre faixas diferentes enquanto houver cor livre;
//         na faixa cinza, a que sobra (de preferência a que nenhuma faixa do menu pediria), com vermelho e rosa por último
//   base  a receita que a fórmula fez para esta coluna, com todos os valores prontos, para partir dela (base.cartao.fundo...)
// O QUE DEFINIR (cor em qualquer formato, também transparente; medida em px, só o número; o resto é texto de CSS)
//   area      fundo, padrao (background-image), tamanho (background-size), texto (dica, "+ Coluna", cabeçalho da Lista). Só vale a da coluna 0
//   coluna    fundo, padrao, tamanho (malha, pauta ou cortiça dentro da coluna), borda, espessura, traco (solid, dashed, dotted), raio, sombra,
//             texto (nome na recolhida), secundario ("+ Adicionar cartão")
//   cabecalho fundo ('transparent' tira), texto, linha (a divisória; neutra, sem a cor do galho), espessura, traco, ponta (none, dot, arrow; sem ela, a seta do mapa vale e a bolinha não), sinal (só
//             imagem, antes e depois, como no cartão: fita, oval, pincelada; com outra chave, como tintas ou lista, o sinal inteiro fica de fora).
//             EM BLOCO, recuado e arredondado como a ideia central do mapa: margem (dos lados; 9 = a largura dos cartões) e raio (sem ele, o canto da
//             ideia central). Só com fundo de outra cor que a da coluna. A divisória e a ponta somem, e antes e depois se medem pelo bloco. Vale
//             na recolhida e na prévia. Ex.: { fundo: S.root.bg, texto: S.root.fg, margem: 9 }; se S.root.shape for none ou circle, sem os três
//             limite: a cor da pílula do número que passou do limite (só com cabeçalho cheio; sem ela, o fundo do cartão)
//             secundario: a cor do número e do "⋯" (só com cabeçalho cheio; sem ela, a do nome)
//   nome      o nome da coluna: fonte, tamanho, peso, caixa (none, uppercase), espaco (letter-spacing)
//   cartao    fundo, borda, espessura, traco (+ double), raio, contorno (um raio por canto, '20px 12px 18px 10px/12px 20px 10px 18px', ou
//             até três que se revezam entre os cartões), sombra, sombraMouse, fundoMouse, folga [direita, embaixo]
//             tracoMouse: o traço com o mouse em cima (solid, dashed, dotted, double). Ex.: { traco: 'dashed', tracoMouse: 'solid' }
//             concluido: quanto da cor fica no cartão concluído, de 0.4 a 1 (a base escolhe 0.55, ou 0.78 em coluna escura ou de cor viva)
//   titulo    cor, fonte, tamanho, altura (de linha), peso, espaco, lado (left, center, right), caixa (none, uppercase; sai none mesmo que o mapa use
//             maiúsculas; vale no cartão, na Lista e no novo cartão). Ex.: { caixa: S.text.caps ? 'uppercase' : 'none', espaco: '.03em' }
//   dados     cor, fonte (geist, inter, grotesk, work, nunito, mono, jet, serif, lora, patrick), tamanho, etiqueta, etiquetaTexto, circulo, circuloTexto,
//             botao e botaoTexto (o "Adicionar" do novo cartão; sem eles, repete o círculo). A letra e o tamanho valem também em "+ Coluna",
//             "Adicionar", "Esc fecha", na dica do pé e no cabeçalho da Lista
//             alerta: a cor da pílula atrás do atraso e de "Bloqueado", no cartão e na Lista. Sem ela, a base a põe sozinha onde o vermelho deixaria de
//             parecer vermelho. Ex.: { alerta: '#fff8ea' }. Se circulo e circuloTexto vêm juntos e a sigla se lê, o círculo pode ser discreto
//   lista     a linha da Lista: fundo, borda, imagem, marca (atrás do título), regua (embaixo dos nomes das colunas da Lista; um fundo de CSS inteiro,
//             ou a peça pronta regua(cor, px)). Uma por quadro: só vale a da coluna 0, como em area.
//             cabecalho, cabecalhoTexto, cabecalhoRaio (0 a 22) e cabecalhoSombra: os nomes das colunas da Lista dentro de um bloco cheio de 32 px, no lugar
//             da régua. Ex.: { cabecalho: S.root.bg, cabecalhoTexto: S.root.fg, cabecalhoRaio: 22 }. cabecalhoImagem: um degradê por cima desse bloco, de
//             beira a beira; sai junto com `cabecalho`. Ex.: { cabecalho: cores[0], cabecalhoImagem: `linear-gradient(90deg,${cores.join()})` }
//             Sem bloco, cabecalhoRaio é o canto da linha dos nomes, que corta a régua que vai até a beira: 0 a deixa inteira
//             fundoMouse: o fundo da linha com o mouse (sem ele, o do cartão, quando a linha tem o mesmo fundo dele). Linha com borda da cor do fundo não tem
//             contorno, e a imagem vai até a beira: cor no pé pede no-repeat border-box, ou se repete no alto. Ex.: 'linear-gradient(...) no-repeat border-box'
//             tinta: a cor que a imagem deixa atrás dos dados, para a base medir a letra e a bolinha contra ela. Ex.: { imagem, tinta: misturar(folha, cor, 0.7) }
//   sinal     a marca do estilo, TROCADA INTEIRA: para somar, { ...base.sinal, ...sublinhado(cor) }; para tirar, {}. Prontas em pecas.js: sublinhado,
//             marcaTexto, mancha, segundoTraco, deslocado, giz, papel, fita, balao; `desenho` faz um traço livre. Para inventar: imagem (fundos do
//             cartão), linha (border-bottom do título), marca (atrás de cada linha do título), tintas [toda cor que passa atrás de texto], folga,
//             lista (imagem na Lista), previa { imagem, marca, sombra }, antes e depois (camadas: margem = inset, largura, altura, fundo, borda, raio,
//             giro = transform, sombra, recorte = clip-path, naFrente, alterna = espelha num cartão a cada três). Camada sem largura nem altura e com
//             margem negativa é um contorno solto: some enquanto o cartão tem o foco do teclado, para não cruzar o anel
// LIMITES. concluido 0.4 a 1; raio e contorno 9 a 22 (no cabeçalho, raio 0 a 22 e margem 0 a 9); tamanho 12 a 28 (dados, 11 a 14); altura 1.1 a 2.2; espessura 0 a 6. Valor em formato errado sai no console.
// LETRAS (id: pesos). geist, inter 400 500 600 700; work 400 500 600; nunito 500 600 700 800; grotesk 500 700; serif, lora, jet 400 600; playfair
//   600 800; mono 400 500 600; caveat 500 700; kalam 400 700; amatic 700; bangers, quill, patrick, marker 400.
// O QUE A BASE GARANTE. Texto a 4,5:1 e sinais a 3:1: a cor que não lê é corrigida sozinha. Trocar borda, fundo ou sombra refaz o que sai deles
//   (sombra do mouse, sinal, Lista). Margens e faixa não mudam aqui.
//   O cartão que pesa pela cor, do fundo ou da mancha, perde parte dela no concluído, até onde tudo ainda se lê; o que pesa pela sombra dura a leva a meio
//   caminho da coluna; o que é só papel branco e traço preto afina o traço para 1 px. O arquivado é tracejado, ou pontilhado de 2 px onde o cartão já é tracejado.
//   Atraso, "Bloqueado" e limite saem em peso 700 se a letra dos dados o tem, senão em 600, e ganham uma placa atrás onde o vermelho viraria branco ou preto.
//   O nome no cabeçalho cheio e na Lista em bloco se lê também contra as cores do degradê que vai de ponta a ponta neles (sinal.imagem, cabecalhoImagem). Fio,
//   risco, desenho em SVG e camada com posição ou tamanho não contam.
//   A cor de `tintas` que não está escrita em nenhum desenho do sinal acompanha o cartão: se a pessoa troca o fundo dele, ela muda o mesmo tanto.
//   O bloco ganha um fio de 1 px só quando o ajuste da pessoa o deixa mais apagado do que de fábrica. O sublinhado do título some no cartão que só tem título.
//   O campo do novo cartão repete a imagem do cartão, menos as camadas presas ao pé. A arquivada da Lista guarda a imagem da linha, fraca como na concluída.
//   O que passa só atrás do título (sinal.marca) não conta para a leitura dos dados: ponha em imagem, antes ou depois o que passa atrás deles.
//   No concluído, a base enfraquece sozinha o risco, o contorno, a marca atrás do título, a etiqueta, o círculo, a imagem da Lista e o contorno solto do sinal.
//   Imagem do cartão sem `tintas` recua sob um véu de 45% da cor do cartão; com `tintas`, perde essas cores, o que fica melhor.
//   Com o mouse, o cartão claro sem fundoMouse leva 7% da cor do galho, e todo fundoMouse, o seu ou o da base, vai só até onde título, dados, etiqueta, alerta e
//   concluído ainda se leem. Na Lista, muda o fundo e o contorno da linha, na cor dela, e a concluída segue fraca. A bolinha que some na linha muda para um tom que se vê.
//   Ao renomear a coluna, sai do cabeçalho o que cruzaria o campo: o contorno solto e os fios a mais de 4 px do pé.
// QUANDO A PESSOA AJUSTA O ESTILO. O que ela muda aparece; o que ela não tocou fica como você fez. Valor que sai de S, cor, faixa ou base acompanha o ajuste
//   e fica sempre: é o melhor caminho. Valor fixo só sai quando ela muda o que ele representa: a caixa, a cor do cartão; a cor do texto, a dos dados e a do
//   título; a linha, a divisória; a letra, a letra. A paleta não tira nada num estilo que não a usa. Se ela muda só o que está em volta (o fundo do mapa, por
//   exemplo), fica o que vem de outra cor de S ou da faixa e a cor do bloco com `margem`, e sai a outra cor escrita à mão. Medidas ficam.
//   Se ela muda a ideia central, o sinal do cabeçalho que sai de outra cor de S ou da faixa fica; no bloco com `margem`, só fica o que acompanha a ideia central.
//   Se a caixa que ela escolheu (doodle, sketch) usa a mesma camada do seu sinal, o seu passa para a outra: as duas aparecem.
// REGRAS. Nada fora da função, nem `await`. Erro dentro dela só devolve este estilo à fórmula. Um estilo nunca importa outro: da Comunidade, copie.
// VER. python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py node tests/toque/estilos-do-quadro/fotografar.mjs <id> '<pasta>/{id}' 5301 src/app/public/lib/quadro-por-estilo/<id>.js
// EXEMPLO
//   import { misturar, papel, sublinhado } from './pecas.js';
//   export const receita = ({ S, cor, base }) => ({ cartao: { fundo: misturar(base.cartao.fundo, cor, 0.08), raio: 12 }, dados: { fonte: 'lora' },
//     sinal: { ...papel(S.text.color), ...sublinhado(cor, 2) } });
const { COMMUNITY } = __m['lib/styles.js'];
const { assinaturaVisual } = __m['lib/visual-guardado.js'];
const grafite = __m['lib/quadro-por-estilo/grafite.js'];
const corporativo = __m['lib/quadro-por-estilo/corporativo.js'];
const editorial = __m['lib/quadro-por-estilo/editorial.js'];
const blueprint = __m['lib/quadro-por-estilo/blueprint.js'];
const tinta = __m['lib/quadro-por-estilo/tinta.js'];
const pena = __m['lib/quadro-por-estilo/pena.js'];
const rabisco = __m['lib/quadro-por-estilo/rabisco.js'];
const sketchnote = __m['lib/quadro-por-estilo/sketchnote.js'];
const caderno = __m['lib/quadro-por-estilo/caderno.js'];
const lousa = __m['lib/quadro-por-estilo/lousa.js'];
const brutalista = __m['lib/quadro-por-estilo/brutalista.js'];
const neon = __m['lib/quadro-por-estilo/neon.js'];
const terminal = __m['lib/quadro-por-estilo/terminal.js'];
const pastel = __m['lib/quadro-por-estilo/pastel.js'];
const aquarela = __m['lib/quadro-por-estilo/aquarela.js'];
const recorte = __m['lib/quadro-por-estilo/recorte.js'];
const manga = __m['lib/quadro-por-estilo/manga.js'];
const selva = __m['lib/quadro-por-estilo/selva.js'];
const slide = __m['lib/quadro-por-estilo/slide.js'];
const colorido = __m['lib/quadro-por-estilo/colorido.js'];
const c1 = __m['lib/quadro-por-estilo/c1.js'];
const c2 = __m['lib/quadro-por-estilo/c2.js'];
const c3 = __m['lib/quadro-por-estilo/c3.js'];
const c4 = __m['lib/quadro-por-estilo/c4.js'];
const c5 = __m['lib/quadro-por-estilo/c5.js'];
const c6 = __m['lib/quadro-por-estilo/c6.js'];
const c7 = __m['lib/quadro-por-estilo/c7.js'];
const c8 = __m['lib/quadro-por-estilo/c8.js'];
const c9 = __m['lib/quadro-por-estilo/c9.js'];
const c10 = __m['lib/quadro-por-estilo/c10.js'];
const c11 = __m['lib/quadro-por-estilo/c11.js'];
const c12 = __m['lib/quadro-por-estilo/c12.js'];
const c13 = __m['lib/quadro-por-estilo/c13.js'];
const c14 = __m['lib/quadro-por-estilo/c14.js'];
const c15 = __m['lib/quadro-por-estilo/c15.js'];

const ARQUIVOS = { grafite, corporativo, editorial, blueprint, tinta, pena, rabisco, sketchnote, caderno, lousa, brutalista, neon, terminal, pastel, aquarela, recorte, manga, selva, slide, colorido, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, c13, c14, c15 };

// Qual arquivo vale para um visual já limpo, e qual é o estilo sem ajuste, para saber o que a pessoa mudou. O da Comunidade é
// reconhecido por `origemDesign` ou, nos quadros antigos sem a origem, por ser igual ao publicado. O pessoal usa o da base dele.
function arquivoDoEstilo(limpo) {
  if (typeof limpo === 'string') return { id: limpo, referencia: limpo };
  const assinatura = limpo.origemDesign ? null : assinaturaVisual(limpo);
  const c = COMMUNITY.find((x) => (limpo.origemDesign ? x.id === limpo.origemDesign : assinaturaVisual(x.visual) === assinatura));
  return c ? { id: c.id, referencia: c.visual } : { id: limpo.base, referencia: limpo.base };
}

const avisados = new Set();
function receitaDoArquivo(id, contexto) {
  try {
    const r = ARQUIVOS[id]?.receita?.(contexto);
    return r && typeof r === 'object' ? r : null;
  } catch (e) {
    if (!avisados.has(id)) { avisados.add(id); console.error(`O arquivo do estilo "${id}" falhou; o quadro usa a fórmula.`, e); }
    return null;
  }
}

Object.defineProperty(exports,'arquivoDoEstilo',{enumerable:true,get:()=>arquivoDoEstilo});
Object.defineProperty(exports,'receitaDoArquivo',{enumerable:true,get:()=>receitaDoArquivo});

})(__m['lib/quadro-por-estilo/index.js']);
__m['lib/estilo-quadro.js'] = {};
(function(exports){
// O visual do quadro. A fórmula lê o estilo do mapa já resolvido (`box`, `text`, `root`, `line`, `palette`, `family`), o arquivo
// do estilo troca o que é só dele (quadro-por-estilo/, com o manual no index.js) e o fim confere a leitura e vira variável de CSS.
const { COL_COLORS } = __m['lib/boards.js'];
const { arquivoDoEstilo, receitaDoArquivo } = __m['lib/quadro-por-estilo/index.js'];
const { avivar, balao, claridade, comAlfa, contraste, deslocado, distancia, fita, giz, legivel, ler, mancha, marcaTexto, matiz, misturar, papel, segundoTraco, sobre, sublinhado, tom, viveza } = __m['lib/quadro-por-estilo/pecas.js'];
const { bgStyle, branchColor, COMMUNITY, edgeStroke, fontCss, resolveStyle, STYLES } = __m['lib/styles.js'];
const { assinaturaVisual, corSegura, visualGuardado } = __m['lib/visual-guardado.js'];

const corDaColuna = (v) => corSegura(v) ? v : '#a1a1aa';

function nomeDoEstiloDoQuadro(quadro) {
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
function estiloDoQuadro(visual) {
  const { area, vars } = resolver(visual, 0);
  return { ...area, ...vars };
}

/**
 * O que muda na coluna de número `n` (a partir de 0). Vai no `style` da coluna e da linha da Lista. `cores` são as cores das faixas,
 * de todas as colunas em ordem: o cartão usa a cor da paleta mais próxima da faixa. Sem elas, vale o galho n.
 */
function estiloDaColuna(visual, n, cores) {
  const primeira = resolver(visual, 0).vars;
  return Object.fromEntries(Object.entries(resolver(visual, n, cores).vars).filter(([k, v]) => primeira[k] !== v));
}

Object.defineProperty(exports,'corDaColuna',{enumerable:true,get:()=>corDaColuna});
Object.defineProperty(exports,'nomeDoEstiloDoQuadro',{enumerable:true,get:()=>nomeDoEstiloDoQuadro});
Object.defineProperty(exports,'estiloDoQuadro',{enumerable:true,get:()=>estiloDoQuadro});
Object.defineProperty(exports,'estiloDaColuna',{enumerable:true,get:()=>estiloDaColuna});

})(__m['lib/estilo-quadro.js']);
__m['lib/layout.js'] = {};
(function(exports){
// Layouts do mapa. Todas as arestas usam a mesma forma (M … C …) para animar entre estilos.
const WIDTH = { note: 220, root: 240, concept: 210, step: 232, substep: 204, example: 232, proof: 232 };
const PALETTE = [
  [0.6, 0.18, 257], [0.64, 0.17, 35], [0.6, 0.15, 155], [0.58, 0.18, 305], [0.7, 0.15, 75], [0.6, 0.12, 205],
];
const color = (i, a) => { const [l, c, h] = PALETTE[((i % PALETTE.length) + PALETTE.length) % PALETTE.length]; return a == null ? `oklch(${l} ${c} ${h})` : `oklch(${l} ${c} ${h} / ${a})`; };
const STYLES = [
  { id: 'radial', label: 'Radial', desc: 'Ideias em arco, passos em lista abaixo' },
  { id: 'mindmap', label: 'Mapa mental', desc: 'Galhos para os dois lados' },
  { id: 'right', label: 'Árvore à direita', desc: 'Tudo cresce para a direita' },
  { id: 'org', label: 'Organograma', desc: 'De cima para baixo, em níveis' },
  { id: 'outline', label: 'Tópicos', desc: 'Lista indentada' },
];
let INDENT = 40, VGAP = 14, HGAP = 56, HG = 56, VG = 12, OG = 24, OVG = 56;

function childrenMap(nodes) {
  const ch = {};
  for (const id in nodes) { const n = nodes[id]; if (n.parentId == null) continue; (ch[n.parentId] ||= []).push(n); }
  for (const k in ch) ch[k].sort((a, b) => a.order - b.order);
  return ch;
}

function estimateH(n) {
  const w = WIDTH[n.type] || 210;
  if (n.type === 'root') { const cpl = (w - 44) / 9.4; return 36 + Math.max(1, Math.ceil(((n.text || 'Tema central').length + 1) / cpl)) * 24; }
  const fs = n.type === 'substep' ? 12.5 : 14;
  const extra = n.type === 'step' ? 9 : 0;
  const pad = n.type === 'example' || n.type === 'proof' ? 52 : 30;
  const cpl = (w - pad) / (fs * 0.52);
  const lines = Math.max(1, Math.ceil(((n.text || '').length + extra + 1) / (cpl * 0.92)));
  let h = (n.type === 'substep' ? 16 : 22) + lines * (fs * 1.45);
  // linha de indicadores (tarefa/responsável/%/prioridade, links, anexos, nota, comentários) acrescenta altura
  const hasTask = n.task && n.task.on;
  const hasInd = hasTask || (n.links && n.links.length) || (n.files && n.files.length) || n.note || (n.comments && n.comments.length) || (n.reactions && Object.keys(n.reactions).length);
  if (hasInd) h += 26;
  return h;
}

function computeLayout(nodes, rootId, heights = {}, style = 'radial', opts = {}) {
  const sv = opts.spaceV ?? 1, sh = opts.spaceH ?? 1;
  INDENT = 40 * sh; VGAP = 14 * sv; HGAP = 56 * sh; HG = 56 * sh; VG = 12 * sv; OG = 24 * sh; OVG = 56 * sv;
  const ch = childrenMap(nodes);
  const kids = (id) => ch[id] || [];
  const widths = opts.widths || {};
  const wOf = (n) => { const max = WIDTH[n.type] || 210; if (n.type === 'root') return max; const w = widths[n.id]; return w ? Math.min(max, Math.max(60, w + 8)) : max; };
  const size = (n) => ({ w: wOf(n), h: heights[n.id] || estimateH(n) });
  const pos = {}, edges = [];
  const root = nodes[rootId];
  const rs = size(root);
  const first = kids(rootId);
  const branchOf = {};
  first.forEach((f, i) => { const walk = (id) => { branchOf[id] = i; kids(id).forEach((c) => walk(c.id)); }; walk(f.id); });

  const setPos = (id, x, y, depth) => {
    const s = size(nodes[id]);
    pos[id] = { x, y, w: s.w, h: s.h, depth, branch: id === rootId ? -1 : branchOf[id], color: id === rootId ? '#18181b' : color(branchOf[id]), stepNo: 0 };
  };
  const C = (x1, y1, a, b, c, d, x2, y2) => `M ${x1} ${y1} C ${a} ${b} ${c} ${d} ${x2} ${y2}`;
  const edge = (id, d, depth, meta) => edges.push({ id, d, meta, color: color(branchOf[id], depth <= 1 ? 0.75 : 0.45), w: depth <= 1 ? 2 : 1.5 });

  // árvore indentada (radial e tópicos)
  const indent = (n, x, y, depth) => {
    setPos(n.id, x, y, depth);
    const p = pos[n.id];
    let cy = y + p.h + VGAP;
    for (const c of kids(n.id)) {
      cy = indent(c, x + INDENT, cy, depth + 1);
      const q = pos[c.id], tx = p.x + (depth === 0 ? 26 : 18), ty = q.y + Math.min(q.h / 2, 22);
      edge(c.id, C(tx, p.y + p.h, tx, ty, tx, ty, q.x, ty), depth + 1, { k: 'indent', p: n.id, txo: depth === 0 ? 26 : 18 });
    }
    return cy;
  };
  const indentW = (id) => { let m = wOf(nodes[id]); for (const c of kids(id)) m = Math.max(m, INDENT + indentW(c.id)); return m; };

  // árvore horizontal (dir 1 = direita, -1 = esquerda)
  const hh = {};
  const subH = (id) => {
    if (hh[id] != null) return hh[id];
    const k = kids(id); const kh = k.reduce((a, c) => a + subH(c.id), 0) + Math.max(0, k.length - 1) * VG;
    return (hh[id] = Math.max(size(nodes[id]).h, kh));
  };
  const horiz = (n, ax, top, depth, dir) => {
    const s = size(n), H = subH(n.id);
    const nx = dir > 0 ? ax : ax - s.w, ny = top + (H - s.h) / 2;
    setPos(n.id, nx, ny, depth);
    const k = kids(n.id); const kh = k.reduce((a, c) => a + subH(c.id), 0) + Math.max(0, k.length - 1) * VG;
    let cy = top + (H - kh) / 2;
    for (const c of k) {
      horiz(c, dir > 0 ? nx + s.w + HG : nx - HG, cy, depth + 1, dir);
      cy += subH(c.id) + VG;
      const q = pos[c.id], x1 = dir > 0 ? nx + s.w : nx, y1 = ny + s.h / 2, x2 = dir > 0 ? q.x : q.x + q.w, y2 = q.y + q.h / 2, mx = (x1 + x2) / 2;
      edge(c.id, C(x1, y1, mx, y1, mx, y2, x2, y2), depth + 1, { k: 'horiz', p: n.id, dir });
    }
  };

  // organograma
  const ww = {};
  const subW = (id) => {
    if (ww[id] != null) return ww[id];
    const k = kids(id); const kw = k.reduce((a, c) => a + subW(c.id), 0) + Math.max(0, k.length - 1) * OG;
    return (ww[id] = Math.max(size(nodes[id]).w, kw));
  };
  const org = (n, left, y, depth) => {
    const s = size(n), W = subW(n.id), nx = left + (W - s.w) / 2;
    setPos(n.id, nx, y, depth);
    const k = kids(n.id); const kw = k.reduce((a, c) => a + subW(c.id), 0) + Math.max(0, k.length - 1) * OG;
    let cx = left + (W - kw) / 2; const rowY = y + s.h + OVG;
    for (const c of k) {
      org(c, cx, rowY, depth + 1);
      cx += subW(c.id) + OG;
      const q = pos[c.id], x1 = nx + s.w / 2, y1 = y + s.h, x2 = q.x + q.w / 2, y2 = q.y, my = (y1 + y2) / 2;
      edge(c.id, C(x1, y1, x1, my, x2, my, x2, y2), depth + 1, { k: 'org', p: n.id });
    }
  };

  if (style === 'org') org(root, -subW(rootId) / 2, -rs.h / 2, 0);
  else if (style === 'right') horiz(root, -rs.w / 2, -subH(rootId) / 2, 0, 1);
  else if (style === 'outline') indent(root, -rs.w / 2, -rs.h / 2, 0);
  else if (style === 'mindmap') {
    setPos(rootId, -rs.w / 2, -rs.h / 2, 0);
    const R = first.filter((_, i) => i % 2 === 0), L = first.filter((_, i) => i % 2 === 1);
    const side = (list, dir) => {
      const total = list.reduce((a, f) => a + subH(f.id), 0) + Math.max(0, list.length - 1) * 24;
      let top = -total / 2;
      for (const f of list) {
        horiz(f, dir > 0 ? rs.w / 2 + 80 : -rs.w / 2 - 80, top, 1, dir);
        top += subH(f.id) + 24;
        const q = pos[f.id], x1 = dir > 0 ? rs.w / 2 : -rs.w / 2, y1 = 0, x2 = dir > 0 ? q.x : q.x + q.w, y2 = q.y + q.h / 2, mx = (x1 + x2) / 2;
        edge(f.id, C(x1, y1, mx, y1, mx, y2, x2, y2), 1, { k: 'horiz', p: rootId, dir });
      }
    };
    side(R, 1); side(L, -1);
  } else {
    setPos(rootId, -rs.w / 2, -rs.h / 2, 0);
    const widths = first.map((f) => indentW(f.id));
    const T = widths.reduce((a, b) => a + b, 0) + HGAP * Math.max(0, first.length - 1);
    const A = Math.min(170, 50 * first.length);
    let left = -T / 2;
    first.forEach((f, i) => {
      const fw = wOf(f);
      const t = T > 0 ? Math.max(-1, Math.min(1, (left + fw / 2) / (T / 2))) : 0;
      indent(f, left, rs.h / 2 + 70 + A * (1 - t * t), 1);
      const q = pos[f.id], sy = rs.h / 2, tx = q.x + q.w / 2, ty = q.y, my = (sy + ty) / 2;
      edge(f.id, C(0, sy, 0, my, tx, my, tx, ty), 1, { k: 'radial', p: rootId });
      left += widths[i] + HGAP;
    });
  }

  // deslocamentos manuais: movem o nó e toda a subárvore
  const anchorY = (q) => (opts.textAnchor ? q.y + Math.min(q.h / 2, opts.textAnchor) : q.y + q.h / 2);
  const off = opts.offsets || {};
  const shift = (id, dx, dy) => { const p = pos[id]; if (!p) return; p.x += dx; p.y += dy; p.moved = true; kids(id).forEach((c) => shift(c.id, dx, dy)); };
  for (const id in off) { const o = off[id]; if (pos[id] && o && (o.dx || o.dy)) shift(id, o.dx || 0, o.dy || 0); }
  // rederiva as arestas a partir das posições finais
  // encaixe: filho quase na altura do pai é alinhado exatamente (leva a subárvore junto)
  if (opts.snap !== false) edges.forEach((e) => {
    const m = e.meta; if (!m || m.k !== 'horiz') return; const p = pos[m.p], q = pos[e.id]; if (!p || !q) return;
    const py = m.p === rootId ? p.y + p.h / 2 : anchorY(p), qy = anchorY(q); const dy = py - qy;
    if (dy !== 0 && Math.abs(dy) <= 8) shift(e.id, 0, dy);
  });
  // margem mínima garantida (ÚLTIMO ajuste de posição, depois do snap): irmãos empilhados na vertical nunca encostam/sobrepõem
  const MIN_GAP = 14;
  for (const pid in ch) {
    const sibs = ch[pid].filter((c) => pos[c.id] && c.id !== '__ghost');
    if (sibs.length < 2) continue;
    const xs = sibs.map((c) => pos[c.id].x), ys = sibs.map((c) => pos[c.id].y);
    const spanX = Math.max(...xs) - Math.min(...xs), spanY = Math.max(...ys) - Math.min(...ys);
    if (spanY < spanX) continue; // só corrige quando os filhos estão empilhados na vertical
    const ord = sibs.sort((a, b) => pos[a.id].y - pos[b.id].y);
    for (let i = 1; i < ord.length; i++) {
      const prev = pos[ord[i - 1].id], cur = pos[ord[i].id];
      const need = prev.y + prev.h + MIN_GAP - cur.y;
      if (need > 0) shift(ord[i].id, 0, need);
    }
  }
  edges.forEach((e) => {
    const m = e.meta; if (!m) return; const p = pos[m.p], q = pos[e.id]; if (!p || !q) return;
    if (m.k === 'indent') { const tx = p.x + m.txo, ty = q.y + Math.min(q.h / 2, 22); e.d = C(tx, p.y + p.h, tx, ty, tx, ty, q.x, ty); }
    else if (m.k === 'horiz') { const dir = q.x + q.w / 2 >= p.x + p.w / 2 ? 1 : -1; const x1 = dir > 0 ? p.x + p.w : p.x, y1 = m.p === rootId ? p.y + p.h / 2 : anchorY(p), x2 = dir > 0 ? q.x : q.x + q.w, y2 = anchorY(q);
      // tronco único por pai: dobra a uma distância fixa do pai, nunca no meio variável
      const gap = m.p === rootId ? 80 : HG; const room = Math.abs(x2 - x1); const trunk = x1 + dir * (room >= gap / 2 + 6 ? gap / 2 : Math.max(6, room / 2));
      e.d = C(x1, y1, trunk, y1, trunk, y2, x2, y2); }
    else if (m.k === 'org') { const x1 = p.x + p.w / 2, y1 = p.y + p.h, x2 = q.x + q.w / 2, y2 = q.y; const room = y2 - y1; const my = y1 + (room >= OVG / 2 + 6 ? OVG / 2 : Math.max(6, room / 2)); e.d = C(x1, y1, x1, my, x2, my, x2, y2); }
    else if (m.k === 'radial') { const sy = p.y + p.h, sx = p.x + p.w / 2, tx = q.x + q.w / 2, ty = q.y, my = (sy + ty) / 2; e.d = C(sx, sy, sx, my, tx, my, tx, ty); }
  });
  for (const pid in ch) { let k = 0; for (const c of ch[pid]) if (c.type === 'step' && c.id !== '__ghost' && pos[c.id]) pos[c.id].stepNo = ++k; }

  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const id in pos) { const p = pos[id]; x0 = Math.min(x0, p.x); y0 = Math.min(y0, p.y); x1 = Math.max(x1, p.x + p.w); y1 = Math.max(y1, p.y + p.h); }
  return { pos, edges, children: ch, bounds: { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } };
}

Object.defineProperty(exports,'WIDTH',{enumerable:true,get:()=>WIDTH});
Object.defineProperty(exports,'PALETTE',{enumerable:true,get:()=>PALETTE});
Object.defineProperty(exports,'color',{enumerable:true,get:()=>color});
Object.defineProperty(exports,'STYLES',{enumerable:true,get:()=>STYLES});
Object.defineProperty(exports,'childrenMap',{enumerable:true,get:()=>childrenMap});
Object.defineProperty(exports,'computeLayout',{enumerable:true,get:()=>computeLayout});

})(__m['lib/layout.js']);
__m['lib/miniatura.js'] = {};
(function(exports){
// A miniatura do cartão da lista (lista.md, "A miniatura do cartão"): o próprio mapa, no estilo e no formato guardados.
// Puro, sem React nem DOM: lê o que a Guarda já traz de cada mapa (ideias, central, formato e `visual`) e devolve
// o fundo (CSS) e uma imagem SVG sem texto. As cores vêm do estilo (styles.js); a única escrita aqui é o contorno `#2a2a2a` da ideia central oval, o mesmo que `nodeBox` usa para ela.
const { computeLayout } = __m['lib/layout.js'];
const { corDaColuna, estiloDaColuna, estiloDoQuadro } = __m['lib/estilo-quadro.js'];
const { bgStyle, branchColor, edgeStroke, edgeWidth, readableText, reshape, resolveStyle } = __m['lib/styles.js'];

const ALTURA = 118; // a altura do alto do cartão, em px
const LARGURA = 250; // a largura de referência do desenho (a menor coluna da grade)
const FOLGA = 12; // a folga de cada lado
const ESCALA_MAXIMA = 0.5; // nunca passa da metade do tamanho real
const NIVEIS = 2; // a ideia central e os níveis 1 e 2

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
const num = (n) => Math.round(n * 100) / 100;

// As ideias à vista no mapa (as escondidas por uma ideia recolhida ficam fora), só até o nível 2.
function ideiasDaMiniatura(m) {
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

const urlDaImagem = (svg) => `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg).replace(/'/g, '%27').replace(/\(/g, '%28').replace(/\)/g, '%29')}`;

// A miniatura de um mapa: { fundo, svg, url, escala, caixa }. `fundo` é o CSS do fundo do estilo.
// Sem `visual`, o estilo é o Grafite (resolveStyle). Sem ideia central, só o fundo.
const guardadas = new WeakMap();
function miniatura(m) {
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
function miniaturaQuadro(h, b, previa = false) {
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

Object.defineProperty(exports,'ALTURA',{enumerable:true,get:()=>ALTURA});
Object.defineProperty(exports,'LARGURA',{enumerable:true,get:()=>LARGURA});
Object.defineProperty(exports,'FOLGA',{enumerable:true,get:()=>FOLGA});
Object.defineProperty(exports,'ESCALA_MAXIMA',{enumerable:true,get:()=>ESCALA_MAXIMA});
Object.defineProperty(exports,'ideiasDaMiniatura',{enumerable:true,get:()=>ideiasDaMiniatura});
Object.defineProperty(exports,'urlDaImagem',{enumerable:true,get:()=>urlDaImagem});
Object.defineProperty(exports,'miniatura',{enumerable:true,get:()=>miniatura});
Object.defineProperty(exports,'miniaturaQuadro',{enumerable:true,get:()=>miniaturaQuadro});

})(__m['lib/miniatura.js']);
__m['components/telas/estilos-do-quadro.js'] = {};
(function(exports){
const { nomeDoEstiloDoQuadro } = __m['lib/estilo-quadro.js'];
const { miniaturaQuadro } = __m['lib/miniatura.js'];
const { COMMUNITY, STYLE_ORDER, STYLES } = __m['lib/styles.js'];
const { assinaturaVisual, nomeVisual, visualGuardado } = __m['lib/visual-guardado.js'];

const prontos = STYLE_ORDER.map((id) => ({ id, nome: STYLES[id].label, visual: id }));
const comunidade = COMMUNITY.map((c) => ({ id: c.id, nome: c.name, visual: { ...c.visual, origemDesign: c.id } }));
const amostra = {
  sections: [{ id: 'a', color: '#a1a1aa' }, { id: 'b', color: '#2f6fdb' }, { id: 'c', color: '#2f9e44' }],
  cards: [{ section: 'a' }, { section: 'a' }, { section: 'a' }, { section: 'b' }, { section: 'b' }, { section: 'c' }],
};
const normal = (v) => v.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase('pt-BR').trim();

function criarPainelDoQuadro(React) {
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

Object.defineProperty(exports,'criarPainelDoQuadro',{enumerable:true,get:()=>criarPainelDoQuadro});

})(__m['components/telas/estilos-do-quadro.js']);
__m['lib/celular.js'] = {};
(function(exports){
// O mapa no celular (E3): o cálculo do enquadrar e os gestos. Puro, sem React; o index.html importa como os outros de lib/.
// Celular é a janela com 900 px ou menos de largura (sistema.md, "Larguras"), com toque ou com mouse.

const CONSULTA = '(max-width: 900px)';
const LETRA_MINIMA = 12; // px na tela, a menor letra das ideias ao abrir
const ZOOM_MAXIMO = 2.5;
const ZOOM_MINIMO = 0.2; // com o mapa maior que isto, o enquadrar pode ir abaixo (ver limiteMinimo)
const MARGEM = 16;
const TOPO = 24;

function eCelular() {
  return typeof matchMedia === 'function' && matchMedia(CONSULTA).matches;
}

// Chama `aoMudar(ehCelular)` quando a janela cruza os 900 px. Devolve quem desliga.
function vigiarCelular(aoMudar) {
  if (typeof matchMedia !== 'function') return () => {};
  const mq = matchMedia(CONSULTA);
  const f = () => aoMudar(mq.matches);
  mq.addEventListener ? mq.addEventListener('change', f) : mq.addListener(f);
  return () => (mq.removeEventListener ? mq.removeEventListener('change', f) : mq.removeListener(f));
}

// A menor letra de ideia, em px do mapa (sem zoom), lida das ideias que estão na tela. 14 se não achar nenhuma.
function menorLetra(raiz) {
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
function zoomDeEnquadrar(b, W, H) {
  const k = Math.min((W - 2 * MARGEM) / Math.max(b.w, 1), (H - 2 * MARGEM) / Math.max(b.h, 1));
  return Math.max(0.01, Math.min(1, k));
}

// O menor zoom que a pinça e o "Reduzir" aceitam: o de sempre, ou o do mapa inteiro se ele for ainda menor.
function limiteMinimo(b, W, H) {
  return Math.min(ZOOM_MINIMO, zoomDeEnquadrar(b, W, H));
}

// "Enquadrar o mapa": mostra o mapa inteiro, centrado. Devolve a vista { k, x, y }.
function enquadrar({ bounds: b, W, H }) {
  const k = zoomDeEnquadrar(b, W, H);
  return { k, x: W / 2 - (b.x + b.w / 2) * k, y: H / 2 - (b.y + b.h / 2) * k };
}

// A vista ao abrir: a maior aproximação que mostra o mapa inteiro, nunca com a letra abaixo de 12 px na tela.
// Se não couber assim, fica nesse limite, com a ideia central no alto e no meio.
// `raiz` é a caixa da ideia central ({ x, y, w, h } do layout); `fonte`, a menor letra em px do mapa (menorLetra).
function abrir({ bounds: b, raiz, W, H, fonte }) {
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
function zoomEm(v, fator, cx, cy, minimo = ZOOM_MINIMO) {
  const k = Math.max(minimo, Math.min(ZOOM_MAXIMO, v.k * fator));
  return { k, x: cx - (cx - v.x) * (k / v.k), y: cy - (cy - v.y) * (k / v.k) };
}

// Os gestos: um dedo arrasta; dois dedos aproximam e afastam (e arrastam junto). Nada aqui muda o mapa.
// `vista()` devolve { k, x, y }; `mudar(v)` a aplica; `minimo()` é o menor zoom. Devolve quem desliga.
function ligarGestos(el, { vista, mudar, minimo = () => ZOOM_MINIMO, ativo = () => true, tocar = (alvo) => { if (alvo.dataset.abrirGalhoCelular) alvo.click(); } }) {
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
function rotular(raiz) {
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
function marcarPrincipal(raiz) {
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
function ligarPagina(raiz = document.body) {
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

Object.defineProperty(exports,'CONSULTA',{enumerable:true,get:()=>CONSULTA});
Object.defineProperty(exports,'LETRA_MINIMA',{enumerable:true,get:()=>LETRA_MINIMA});
Object.defineProperty(exports,'ZOOM_MAXIMO',{enumerable:true,get:()=>ZOOM_MAXIMO});
Object.defineProperty(exports,'ZOOM_MINIMO',{enumerable:true,get:()=>ZOOM_MINIMO});
Object.defineProperty(exports,'eCelular',{enumerable:true,get:()=>eCelular});
Object.defineProperty(exports,'vigiarCelular',{enumerable:true,get:()=>vigiarCelular});
Object.defineProperty(exports,'menorLetra',{enumerable:true,get:()=>menorLetra});
Object.defineProperty(exports,'zoomDeEnquadrar',{enumerable:true,get:()=>zoomDeEnquadrar});
Object.defineProperty(exports,'limiteMinimo',{enumerable:true,get:()=>limiteMinimo});
Object.defineProperty(exports,'enquadrar',{enumerable:true,get:()=>enquadrar});
Object.defineProperty(exports,'abrir',{enumerable:true,get:()=>abrir});
Object.defineProperty(exports,'zoomEm',{enumerable:true,get:()=>zoomEm});
Object.defineProperty(exports,'ligarGestos',{enumerable:true,get:()=>ligarGestos});
Object.defineProperty(exports,'rotular',{enumerable:true,get:()=>rotular});
Object.defineProperty(exports,'marcarPrincipal',{enumerable:true,get:()=>marcarPrincipal});
Object.defineProperty(exports,'ligarPagina',{enumerable:true,get:()=>ligarPagina});

})(__m['lib/celular.js']);
__m['lib/zip.js'] = {};
(function(exports){
exports.makeZip = () => { throw new Error('Quadro somente para leitura'); };
})(__m['lib/zip.js']);
__m['lib/features.js'] = {};
(function(exports){
// Funções puras: importar/exportar, templates, IA simulada, renderização em PNG.
const STOP = new Set('para como com sem mais menos uma umas uns dos das que por pelo pela nos nas num numa isso esse essa este esta aos seu sua seus suas quando onde qual quais sobre entre depois antes ainda muito pouco cada todo toda todos todas fazer'.split(' '));

const TEMPLATES = [
  { id: 'projeto', name: 'Plano de projeto', desc: 'Objetivo, entregas, prazos e riscos', md: `# Nome do projeto
- Objetivo
  - Definir o resultado esperado
  - Definir como medir o sucesso
- Entregas
  - Listar as entregas principais
  - Ordenar por prioridade
- Prazos
  - Marcar a data final
  - Dividir em marcos
- Riscos
  - Listar o que pode dar errado
  - Definir um plano B para cada risco` },
  { id: 'estudo', name: 'Estudo de um tema', desc: 'Conceitos, exemplos e revisão', md: `# Tema de estudo
- Conceitos principais
  - Ler o capítulo de introdução
  - Anotar as definições
- Exemplos
  - Resolver três exercícios
- Dúvidas
- Revisão
  - Revisar no dia seguinte
  - Revisar depois de uma semana` },
  { id: 'reuniao', name: 'Reunião', desc: 'Pauta, decisões e próximos passos', md: `# Reunião
- Pauta
- Decisões
- Próximos passos
  - Definir responsáveis
  - Definir prazos
- Pendências` },
  { id: 'swot', name: 'Análise SWOT', desc: 'Forças, fraquezas, oportunidades, ameaças', md: `# Análise SWOT
- Forças
- Fraquezas
- Oportunidades
- Ameaças` },
  { id: 'brainstorm', name: 'Brainstorm', desc: 'Ideias soltas para agrupar depois', md: `# Pergunta do brainstorm
- Ideia 1
- Ideia 2
- Ideia 3
- Ideia 4` },
  { id: 'lancamento', name: 'Lançamento de produto', desc: 'Público, oferta, divulgação e métricas', md: `# Lançamento
- Público
  - Descrever quem compra
- Oferta
  - Definir preço
  - Definir bônus
- Divulgação
  - Escolher os canais
  - Montar o calendário
- Métricas
  - Definir a meta de vendas` },
];

const typeFor = (depth, text) => {
  if (depth === 0) return 'root';
  if (/^(ex(emplo)?\s*[:.-])/i.test(text)) return 'example';
  if (/^(prova|dado|fonte)\s*[:.-]/i.test(text)) return 'proof';
  return depth === 1 ? 'concept' : depth === 2 ? 'step' : 'substep';
};
const clean = (t) => { const r = t.replace(/^(ex(emplo)?|prova|dado|fonte)\s*[:.-]\s*/i, '').trim(); return r ? r[0].toUpperCase() + r.slice(1) : r; };

// Texto indentado / Markdown -> [{depth, text, note}]
function parseOutline(src) {
  const rows = [];
  for (const raw of String(src || '').replace(/\r/g, '').split('\n')) {
    if (!raw.trim()) continue;
    const quote = raw.trim().match(/^>\s?(.*)$/);
    if (quote && rows.length) { const r = rows[rows.length - 1]; r.note = (r.note ? r.note + '\n' : '') + quote[1]; continue; }
    const h = raw.match(/^\s*(#{1,6})\s+(.*)$/);
    if (h) { rows.push({ lvl: h[1].length - 1, heading: true, text: h[2].trim() }); continue; }
    const ind = raw.match(/^[\t ]*/)[0].replace(/\t/g, '  ').length;
    const text = raw.trim().replace(/^([-*+•]|\d+[.)])\s+/, '').replace(/^\[( |x)\]\s*/i, '');
    rows.push({ lvl: null, ind, text });
  }
  if (!rows.length) return [];
  const headMax = rows.filter((r) => r.heading).reduce((a, r) => Math.max(a, r.lvl), -1);
  const inds = [...new Set(rows.filter((r) => !r.heading).map((r) => r.ind))].sort((a, b) => a - b);
  rows.forEach((r) => { if (!r.heading) r.lvl = headMax + 1 + inds.indexOf(r.ind); });
  const min = Math.min(...rows.map((r) => r.lvl));
  rows.forEach((r) => (r.lvl -= min));
  const tops = rows.filter((r) => r.lvl === 0).length;
  if (tops > 1 || rows[0].lvl !== 0) { rows.forEach((r) => (r.lvl += 1)); rows.unshift({ lvl: 0, text: 'Mapa importado' }); }
  let prev = 0;
  return rows.map((r, i) => { const d = i === 0 ? 0 : Math.max(1, Math.min(r.lvl, prev + 1)); prev = d; return { depth: d, text: r.text, note: r.note || '' }; });
}

// [{depth,text,note}] -> nodes
function rowsToNodes(rows, uid, by, method) {
  const nodes = {}; const stack = []; let rootId = null; const at = Date.now();
  rows.forEach((r) => {
    const id = uid('n'); const parent = r.depth === 0 ? null : stack[r.depth - 1];
    const order = parent ? Object.values(nodes).filter((n) => n.parentId === parent).length + 1 : 0;
    let type = typeFor(r.depth, r.text); if (method === 'livre' && (type === 'concept' || type === 'step' || type === 'substep')) type = 'note';
    const text = type === 'example' || type === 'proof' ? clean(r.text) : r.text;
    nodes[id] = { id, parentId: parent || null, text, type, order, confirmed: true, ai: null, note: r.note || '', by, at };
    if (r.depth === 0) rootId = id;
    stack[r.depth] = id; stack.length = r.depth + 1;
  });
  return { nodes, rootId };
}

const kidsOf = (nodes, id) => Object.values(nodes).filter((n) => n.parentId === id).sort((a, b) => a.order - b.order);

function toMarkdown(m, opts = {}) {
  const notes = opts.notes !== false; const rootId = opts.branchId || m.rootId;
  const out = [];
  const walk = (id, d) => {
    const n = m.nodes[id];
    const label = (n.emoji ? n.emoji + ' ' : '') + (n.type === 'example' ? 'Exemplo: ' : n.type === 'proof' ? 'Prova: ' : '') + (n.text || '');
    if (d === 0) out.push('# ' + label); else if (d === 1) out.push('', '## ' + label); else out.push('  '.repeat(d - 2) + '- ' + label);
    const pad = d <= 1 ? '' : '  '.repeat(d - 1);
    if (notes && n.note) n.note.split('\n').forEach((l) => out.push(pad + '> ' + l));
    (n.links || []).forEach((l) => out.push(pad + (d <= 1 ? '' : '  ') + `[${l.title}](${l.url})`));
    kidsOf(m.nodes, id).forEach((k) => walk(k.id, d + 1));
  };
  walk(rootId, 0);
  return out.join('\n') + '\n';
}
function toText(m, opts = {}) {
  const rootId = opts.branchId || m.rootId;
  const out = [];
  const walk = (id, d) => { const n = m.nodes[id]; out.push('\t'.repeat(d) + (n.text || '')); kidsOf(m.nodes, id).forEach((k) => walk(k.id, d + 1)); };
  walk(rootId, 0);
  return out.join('\n') + '\n';
}
function download(name, data, mime) {
  const blob = data instanceof Blob ? data : new Blob([data], { type: mime });
  const url = URL.createObjectURL(blob); const a = document.createElement('a');
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
const slug = (s) => (s || 'mapa').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'mapa';

const FILL = { note: '#ffffff', root: '#18181b', concept: '#ffffff', step: 'oklch(0.96 0.026 250)', substep: '#f4f4f5', example: 'oklch(0.975 0.055 95)', proof: 'oklch(0.965 0.04 155)' };
const STROKE = { note: '#d4d4d8', root: '#18181b', step: 'oklch(0.86 0.06 252)', substep: '#e4e4e7', example: 'oklch(0.88 0.1 92)', proof: 'oklch(0.85 0.08 155)' };
// As letras que o desenho vai usar: as do estilo e das ideias (e a do título, no post e no vídeo), só as que vêm de fora.
function letrasDoDesenho(m, lay, S, SS, post) {
  const doProduto = new Set(Object.values(SS.FONTS).map((f) => f.css.split(',')[0]));
  const letras = new Map();
  const juntar = (css, peso, italico, texto) => {
    const primeira = String(css).split(',')[0].trim();
    if (!doProduto.has(primeira)) return;
    const familia = primeira.replace(/["']/g, '');
    const chave = `${italico ? 'italic ' : ''}${peso} 16px "${familia}"`;
    const l = letras.get(chave) || { familia, fonte: chave, sinais: new Set('Aa') };
    for (const c of texto + texto.toUpperCase()) l.sinais.add(c);
    letras.set(chave, l);
  };
  for (const id in lay.pos) {
    const p = lay.pos[id]; const n = (lay.nodes || m.nodes)[id]; if (!n || id === '__ghost') continue;
    const box = SS.nodeBox(S, n, { depth: p.depth, branch: p.branch }); const st = n.style || {};
    juntar(st.font ? SS.fontCss(st.font) : box.fontFamily, st.bold ? 700 : st.weight || box.fontWeight || 400, st.italic, String(n.text || ''));
  }
  if (post) juntar(SS.fontCss(S.root.font || S.text.font), 700, false, m.title || '');
  return [...letras.values()].map((l) => ({ familia: l.familia, fonte: l.fonte, texto: [...l.sinais].join('') }));
}
// A folha (`<link>` do index.html) que pede a família: 'pronta', 'falhou' ou 'esperando'.
function folhaDe(doc, familia) {
  const pedido = `family=${familia.replace(/ /g, '+')}`;
  const folhas = [...doc.querySelectorAll('link[href^="https://fonts.googleapis.com/css2"]')]
    .filter((l) => l.getAttribute('href').split('&').join('?').split('?').some((p) => p === pedido || p.startsWith(pedido + ':')));
  if (!folhas.length || folhas.some((l) => l.sheet && l.media !== 'print' && !l.dataset.falhou)) return 'pronta';
  return folhas.every((l) => l.dataset.falhou) ? 'falhou' : 'esperando';
}
// Espera a folha e depois a letra, tudo dentro do prazo. `false`: a letra faltou (a lista do `load` veio vazia, ou não veio a tempo).
async function esperarLetras(letras, { doc = document, prazo = 4000 } = {}) {
  if (!doc.fonts?.load) return true;
  let acabou = false; let relogio;
  const fim = new Promise((r) => { relogio = setTimeout(() => r(false), prazo); });
  const uma = async ({ familia, fonte, texto }) => {
    while (!acabou) {
      const folha = folhaDe(doc, familia);
      if (folha === 'falhou') return false;
      if (folha === 'pronta') {
        try { return (await doc.fonts.load(fonte, texto)).length > 0; } catch { return false; }
      }
      await new Promise((r) => setTimeout(r, 50));
    }
    return false;
  };
  try {
    return await Promise.race([Promise.all(letras.map(uma)).then((r) => r.every(Boolean)), fim]);
  } finally { acabou = true; clearTimeout(relogio); }
}
// Desenha o mapa respeitando o estilo visual. post: null | '1x1' | '9x16' | '16x9'
function renderCanvas(m, lay, S, SS, post) {
  const b = lay.bounds, pad = 56, sc = 2;
  const mapW = b.w + pad * 2, mapH = b.h + pad * 2;
  const draw = (c) => {
    c.translate(pad - b.x, pad - b.y); c.lineCap = 'round'; c.lineJoin = 'round';
    const labels = [];
    lay.edges.forEach((e) => {
      const p = lay.pos[e.id], n = lay.nodes && lay.nodes[e.id]; if (!p || e.id === '__ghost') return;
      const ns = (n && n.style) || {};
      const col = ns.lineColor || SS.edgeStroke(S, p.branch, p.depth, n && n.color);
      const lw = ns.lineWidth || SS.edgeWidth(S, p.depth);
      c.save(); if (S.line.glow) { c.shadowColor = col; c.shadowBlur = 10; }
      c.strokeStyle = col; c.lineWidth = lw; if (S.line.dash || ns.lineDash) c.setLineDash([lw * 4, lw * 3]);
      c.stroke(new Path2D(SS.reshape(e.d, S.line.shape, e.id))); c.restore();
      if (ns.lineLabel) labels.push([bezMid(e.d), ns.lineLabel]);
    });
    (m.conns || []).forEach((k) => { const d = connPath(lay, k); if (!d) return; c.save(); const col = k.color || S.text.muted; const lw = k.width || 1.5; c.strokeStyle = col; c.lineWidth = lw; if (k.dash) c.setLineDash([lw * 4, lw * 3]); else c.setLineDash([6, 5]); c.stroke(new Path2D(d)); c.restore(); if (k.label) labels.push([bezMid(d), k.label]); });
    for (const id in lay.pos) {
      const p = lay.pos[id], n = (lay.nodes || m.nodes)[id]; if (!n || id === '__ghost') continue;
      const box = SS.nodeBox(S, n, { depth: p.depth, branch: p.branch }); const st = n.style || {};
      const r = typeof box.borderRadius === 'number' ? Math.min(box.borderRadius, p.h / 2) : 12;
      const solid = (v) => v && typeof v === 'string' && !/gradient|transparent|^none/.test(v) ? v : null;
      const bgc = solid(box.background); const bm = String(box.border || '').match(/([\d.]+)px \w+ (.+)$/);
      const ubm = String(box.borderBottom || '').match(/([\d.]+)px \w+ (.+)$/);
      c.save();
      if (/gradient/.test(String(box.background))) { const mm = String(box.background).match(/(oklch\([^)]+\)|#[0-9a-f]{3,8}|rgba?\([^)]+\))/i); if (mm) { c.globalAlpha = 0.8; c.fillStyle = mm[1]; c.beginPath(); c.roundRect(p.x, p.y + p.h * 0.18, p.w, p.h * 0.66, 4); c.fill(); c.globalAlpha = 1; } }
      if (bgc) { if (S.box.shadow === 'hard' && n.type !== 'root') { c.fillStyle = bm ? bm[2] : '#000'; c.beginPath(); c.roundRect(p.x + 4, p.y + 4, p.w, p.h, r); c.fill(); } if (S.box.shadow === 'glow' && bm) { c.shadowColor = bm[2]; c.shadowBlur = 14; } c.fillStyle = bgc; c.beginPath(); c.roundRect(p.x, p.y, p.w, p.h, r); c.fill(); c.shadowBlur = 0; }
      if (bm && parseFloat(bm[1]) > 0) { c.strokeStyle = bm[2]; c.lineWidth = parseFloat(bm[1]); if (/dashed/.test(box.border)) c.setLineDash([5, 4]); c.beginPath(); c.roundRect(p.x, p.y, p.w, p.h, r); c.stroke(); c.setLineDash([]); }
      if (ubm) { c.strokeStyle = ubm[2]; c.lineWidth = parseFloat(ubm[1]); c.beginPath(); c.moveTo(p.x, p.y + p.h); c.lineTo(p.x + p.w, p.y + p.h); c.stroke(); }
      const fs = parseFloat(st.size || box.fontSize) || 14; const fam = st.font ? SS.fontCss(st.font) : box.fontFamily;
      c.font = `${st.italic ? 'italic ' : ''}${st.bold ? 700 : st.weight || box.fontWeight || 400} ${fs}px ${fam}`; c.fillStyle = st.textColor || box.color || '#18181b'; c.textBaseline = 'top';
      let text = (n.emoji ? n.emoji + ' ' : '') + String(n.text || '').replace(/\*\*|__|\*/g, '').replace(/\n/g, ' ');
      let badgeW = 0;
      if (n.type === 'step' && S.ind.stepNo) { const lbl = ('PASSO ' + p.stepNo); c.save(); c.font = `600 10.5px 'Geist Mono', monospace`; badgeW = c.measureText(lbl).width + 12; c.restore(); n.__badge = lbl; }
      if (S.text.caps && n.type !== 'root') text = text.toUpperCase();
      const root = n.type === 'root'; const px = root ? 22 : 14, maxW = p.w - px * 2, lh = fs * 1.4;
      const words = text.split(/\s+/); const lines = []; let line = '';
      words.forEach((w) => { const t = line ? line + ' ' + w : w; if (c.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t; });
      if (line) lines.push(line);
      const top = p.y + (p.h - lines.length * lh) / 2;
      if (badgeW) { const bx = p.x + px, by = top + (lh - 18) / 2; c.save(); c.fillStyle = S.types.on ? S.types.stepFg : (st.textColor || box.color || S.text.color); c.beginPath(); c.roundRect(bx, by, badgeW, 18, 4); c.fill(); c.fillStyle = S.bg.color; c.font = `600 10.5px 'Geist Mono', monospace`; c.textBaseline = 'middle'; c.fillText(n.__badge, bx + 6, by + 9.5); c.restore(); delete n.__badge; }
      lines.forEach((l, i) => { const lw = c.measureText(l).width; c.fillText(l, root ? p.x + (p.w - lw) / 2 : p.x + px + (i === 0 ? badgeW + (badgeW ? 8 : 0) : 0), top + i * lh); });
      c.restore();
    }
    labels.forEach(([mid, text]) => { if (!mid) return; c.save(); c.font = "500 12px 'Geist', system-ui, sans-serif"; c.textAlign = 'center'; c.textBaseline = 'middle'; const w = c.measureText(text).width; c.fillStyle = S.bg.color; c.fillRect(mid.x - w / 2 - 5, mid.y - 9, w + 10, 18); c.fillStyle = S.text.color; c.fillText(text, mid.x, mid.y); c.restore(); });
  };
  const fill = (c, W, H) => { c.fillStyle = S.bg.color; c.fillRect(0, 0, W, H); const pat = S.bg.patternColor; c.fillStyle = pat; const step = S.bg.pattern === 'grid' || S.bg.pattern === 'blueprint' ? 40 : S.bg.pattern === 'lines' ? 32 : 22;
    if (S.bg.pattern === 'dots' || S.bg.pattern === 'halftone') for (let x = 0; x < W; x += step) for (let y = 0; y < H; y += step) { c.beginPath(); c.arc(x, y, 1, 0, 7); c.fill(); }
    if (S.bg.pattern === 'grid' || S.bg.pattern === 'blueprint' || S.bg.pattern === 'lines') { c.strokeStyle = pat; c.lineWidth = 1; for (let y = 0; y < H; y += step) { c.beginPath(); c.moveTo(0, y); c.lineTo(W, y); c.stroke(); } if (S.bg.pattern !== 'lines') for (let x = 0; x < W; x += step) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, H); c.stroke(); } } };
  if (!post) {
    const cv = document.createElement('canvas'); cv.width = mapW * sc; cv.height = mapH * sc; const c = cv.getContext('2d'); c.scale(sc, sc); fill(c, mapW, mapH); draw(c); return cv;
  }
  const [W, H] = post === '9x16' ? [1080, 1920] : post === '16x9' ? [1920, 1080] : [1080, 1080];
  const cv = document.createElement('canvas'); cv.width = W; cv.height = H; const c = cv.getContext('2d'); fill(c, W, H);
  const head = post === '16x9' ? 150 : 200, foot = 110, side = 70;
  c.fillStyle = S.text.color; c.textBaseline = 'top'; c.font = `700 ${post === '9x16' ? 64 : 56}px ${SS.fontCss(S.root.font || S.text.font)}`;
  const title = m.title || ''; const tw = c.measureText(title).width; c.fillText(title.length > 60 ? title.slice(0, 58) + '…' : title, Math.max(side, (W - tw) / 2), post === '16x9' ? 56 : 80);
  const avW = W - side * 2, avH = H - head - foot; const k = Math.min(avW / mapW, avH / mapH, 2.2);
  c.save(); c.translate((W - mapW * k) / 2, head + (avH - mapH * k) / 2); c.scale(k, k); draw(c); c.restore();
  c.font = `500 26px 'Geist', system-ui, sans-serif`; c.fillStyle = S.text.muted; const sig = (m.author ? m.author + '  ·  ' : '') + 'feito no Ramifica'; const sw = c.measureText(sig).width; c.fillText(sig, (W - sw) / 2, H - foot + 36);
  return cv;
}
const tint = (hex) => hex + '1f';
const bezMid = (d) => {
  const m = d && d.match(/^M ([-\d.]+) ([-\d.]+) C ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)/);
  if (!m) { const m2 = d && d.match(/^M ([-\d.]+) ([-\d.]+)[\s\S]* ([-\d.]+) ([-\d.]+)$/); return m2 ? { x: (+m2[1] + +m2[3]) / 2, y: (+m2[2] + +m2[4]) / 2 } : null; }
  const [, x1, y1, c1x, c1y, c2x, c2y, x2, y2] = m.map(Number);
  return { x: 0.125 * x1 + 0.375 * c1x + 0.375 * c2x + 0.125 * x2, y: 0.125 * y1 + 0.375 * c1y + 0.375 * c2y + 0.125 * y2 };
};
function printImage(dataUrl, title, opts = {}) {
  const landscape = opts.w && opts.h ? opts.w >= opts.h : true;
  const foot = [title, opts.author].filter(Boolean).join(' · ').replace(/</g, '');
  const f = document.createElement('iframe');
  f.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0';
  document.body.appendChild(f);
  const d = f.contentDocument;
  d.open(); d.write(`<!doctype html><title>${title.replace(/</g, '')}</title><style>@page{size:${landscape ? 'landscape' : 'portrait'};margin:14mm}body{margin:0;font-family:system-ui;min-height:92vh;display:flex;flex-direction:column;align-items:center;justify-content:center}img{max-width:100%;max-height:82vh;display:block}footer{font-size:11px;color:#777;margin-top:14px;text-align:center}</style><img src="${dataUrl}"><footer>${foot}</footer>`); d.close();
  const img = d.querySelector('img');
  const go = () => { try { f.contentWindow.focus(); f.contentWindow.print(); } catch (e) {} setTimeout(() => f.remove(), 60000); };
  if (img.complete) setTimeout(go, 100); else img.onload = () => setTimeout(go, 100);
}

// lado de um nó: 'l' | 'r' | 't' | 'b'  → ponto na borda + direção normal
function sidePoint(p, side) {
  switch (side) {
    case 'l': return { x: p.x, y: p.y + p.h / 2, nx: -1, ny: 0 };
    case 'r': return { x: p.x + p.w, y: p.y + p.h / 2, nx: 1, ny: 0 };
    case 't': return { x: p.x + p.w / 2, y: p.y, nx: 0, ny: -1 };
    default: return { x: p.x + p.w / 2, y: p.y + p.h, nx: 0, ny: 1 };
  }
}
// lado mais próximo de um ponto (com margem "magnética" em px de mapa)
function nearestSide(p, x, y) {
  const c = [['l', p.x, p.y + p.h / 2], ['r', p.x + p.w, p.y + p.h / 2], ['t', p.x + p.w / 2, p.y], ['b', p.x + p.w / 2, p.y + p.h]];
  let best = 'r', bd = Infinity; c.forEach(([s, sx, sy]) => { const d = Math.hypot(sx - x, sy - y); if (d < bd) { bd = d; best = s; } });
  return { side: best, dist: bd };
}
function connGeom(lay, k) {
  const fl = lay.floats || {};
  const a = lay.pos[k.from] || fl[k.from], b = lay.pos[k.to] || fl[k.to]; if (!a || !b) return null;
  const ac = { x: a.x + a.w / 2, y: a.y + a.h / 2 }, bc = { x: b.x + b.w / 2, y: b.y + b.h / 2 };
  const horiz = Math.abs(bc.x - ac.x) > Math.abs(bc.y - ac.y);
  const autoA = horiz ? (bc.x > ac.x ? 'r' : 'l') : (bc.y > ac.y ? 'b' : 't');
  const autoB = horiz ? (bc.x > ac.x ? 'l' : 'r') : (bc.y > ac.y ? 't' : 'b');
  const P1 = sidePoint(a, k.fromSide || autoA), P2 = sidePoint(b, k.toSide || autoB);
  const dist = Math.hypot(P2.x - P1.x, P2.y - P1.y); const reach = Math.max(40, Math.min(160, dist * 0.45));
  const g = { x1: P1.x, y1: P1.y, c1x: P1.x + P1.nx * reach, c1y: P1.y + P1.ny * reach, c2x: P2.x + P2.nx * reach, c2y: P2.y + P2.ny * reach, x2: P2.x, y2: P2.y };
  if (!k.fromSide && !k.toSide) { const mx = (g.x1 + g.x2) / 2, my = (g.y1 + g.y2) / 2; if (horiz) { g.c1x = mx; g.c1y = g.y1 - 40; g.c2x = mx; g.c2y = g.y2 - 40; } else { g.c1x = g.x1 + 50; g.c1y = my; g.c2x = g.x2 + 50; g.c2y = my; } }
  if (k.c1) { g.c1x += k.c1.dx || 0; g.c1y += k.c1.dy || 0; }
  if (k.c2) { g.c2x += k.c2.dx || 0; g.c2y += k.c2.dy || 0; }
  return g;
}
function connPath(lay, k) {
  const g = connGeom(lay, k); if (!g) return null;
  return `M ${g.x1} ${g.y1} C ${g.c1x} ${g.c1y} ${g.c2x} ${g.c2y} ${g.x2} ${g.y2}`;
}

// ---------- IA simulada ----------
const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : s);
const low = (s) => (/^[A-ZÀ-Ú][a-zà-ú]/.test(s) ? s[0].toLowerCase() + s.slice(1) : s);
function aiGenerate(input) {
  const src = String(input || '').trim();
  const lines = src.split('\n').filter((l) => l.trim());
  if (lines.length >= 3) return parseOutline(src);
  if (src.length > 140) {
    const sents = src.replace(/\s+/g, ' ').split(/(?<=[.!?;])\s+/).map((s) => s.trim()).filter((s) => s.length > 3);
    const short = (s, n) => s.replace(/[.!?;:]+$/, '').split(' ').slice(0, n).join(' ');
    const rows = [{ depth: 0, text: short(sents[0], 6) }];
    sents.slice(0, 7).forEach((s) => rows.push({ depth: 1, text: cap(short(s, 6)), note: s }));
    return rows;
  }
  const t = src.replace(/[.!?]+$/, '') || 'Novo tema';
  return [
    { depth: 0, text: cap(t) },
    { depth: 1, text: `O que é ${low(t)}` },
    { depth: 1, text: 'Por que importa' },
    { depth: 2, text: `Exemplo: um caso real em que ${low(t)} fez diferença` },
    { depth: 1, text: 'Como começar' },
    { depth: 2, text: 'Definir o objetivo' },
    { depth: 2, text: 'Levantar o que já existe' },
    { depth: 2, text: 'Fazer um primeiro teste pequeno' },
    { depth: 1, text: 'Erros comuns' },
    { depth: 1, text: 'Como medir o resultado' },
  ];
}
function aiExpand(n) {
  const t = low(n.text || 'isso');
  if (n.type === 'root') return [{ type: 'concept', text: `Objetivo de ${t}` }, { type: 'concept', text: 'Recursos necessários' }, { type: 'concept', text: 'Obstáculos' }];
  if (n.type === 'concept') return [{ type: 'step', text: `Entender o ponto de partida de ${t}` }, { type: 'step', text: 'Escolher a primeira ação' }, { type: 'step', text: 'Revisar o resultado' }];
  if (n.type === 'note') return [{ type: 'note', text: `Detalhe de ${t}` }, { type: 'note', text: 'Por que isso importa' }, { type: 'example', text: `Um caso prático de ${t}` }];
  if (n.type === 'step') return [{ type: 'substep', text: 'Separar o que é preciso' }, { type: 'substep', text: 'Executar a primeira parte' }, { type: 'substep', text: 'Conferir antes de seguir' }];
  return [];
}
function aiShorten(text) {
  const t = String(text || '').replace(/\s+/g, ' ').trim();
  const cut = t.split(/[,;:(—–-]\s/)[0].replace(/\b(muito|bastante|realmente|basicamente|simplesmente|praticamente|que é|de fato)\b\s*/gi, '').trim();
  const w = cut.split(' ');
  return w.length > 7 ? w.slice(0, 7).join(' ') + '…' : cut;
}
function aiNote(n, parent) {
  const t = n.text || 'este item';
  if (n.type === 'root') return `Visão geral de “${t}”. Os galhos principais dividem o tema em partes que podem ser trabalhadas separadamente.`;
  if (n.type === 'concept') return `“${t}” é uma das partes de ${parent ? '“' + parent.text + '”' : 'o tema'}. Vale definir em uma frase o que entra e o que fica de fora.`;
  if (n.type === 'step') return `Para concluir “${t}”, defina quem faz, quando termina e como saber que ficou pronto.`;
  if (n.type === 'substep') return `Detalhe de execução. Se levar mais de um dia, vale virar um passo próprio.`;
  return `Guarde a fonte ou o contexto de “${t}” para consultar depois.`;
}
const words = (s) => (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').split(/[^a-z0-9]+/).filter((w) => w.length >= 4 && !STOP.has(w));
function aiGroup(nodes, rootId) {
  const first = kidsOf(nodes, rootId);
  const count = {}; first.forEach((n) => new Set(words(n.text)).forEach((w) => (count[w] = (count[w] || []).concat(n.id))));
  const groups = []; const used = new Set();
  Object.entries(count).filter(([, ids]) => ids.length >= 2).sort((a, b) => b[1].length - a[1].length).forEach(([w, ids]) => {
    const free = ids.filter((id) => !used.has(id)); if (free.length < 2) return;
    free.forEach((id) => used.add(id)); groups.push({ label: cap(w), ids: free });
  });
  return groups;
}
function aiTidy(nodes) {
  const out = { ...nodes }; let changes = 0;
  const rank = { concept: 0, step: 0, substep: 0, example: 1, proof: 2 };
  for (const id in out) {
    const n = out[id]; const t = cap((n.text || '').replace(/\s+/g, ' ').trim());
    if (t !== n.text) { out[id] = { ...n, text: t }; changes++; }
  }
  const parents = new Set(Object.values(out).map((n) => n.parentId).filter(Boolean));
  parents.forEach((pid) => {
    const ks = kidsOf(out, pid); const sorted = [...ks].sort((a, b) => (rank[a.type] ?? 0) - (rank[b.type] ?? 0) || a.order - b.order);
    sorted.forEach((k, i) => { if (ks[i].id !== k.id) changes++; if (k.order !== i + 1) out[k.id] = { ...out[k.id], order: i + 1 }; });
  });
  return { nodes: out, changes };
}
function aiBalance(nodes, rootId) {
  const size = (id) => 1 + kidsOf(nodes, id).reduce((a, k) => a + size(k.id), 0);
  const first = kidsOf(nodes, rootId).map((n) => ({ n, s: size(n.id) })).sort((a, b) => b.s - a.s);
  const L = [], R = []; let ls = 0, rs = 0;
  first.forEach((x) => { if (rs <= ls) { R.push(x); rs += x.s; } else { L.push(x); ls += x.s; } });
  const seq = []; for (let i = 0; i < Math.max(L.length, R.length); i++) { if (R[i]) seq.push(R[i].n); if (L[i]) seq.push(L[i].n); }
  const out = { ...nodes }; seq.forEach((n, i) => (out[n.id] = { ...out[n.id], order: i + 1 }));
  return out;
}

// domínio autorizado para o embed: exato, ou subdomínio quando allowSubdomains; sem lista ou sem host, nega
function embedHostAllowed(host, cfg) {
  if (!cfg || !cfg.on) return false;
  const list = (cfg.domains || []).map((d) => String(d).toLowerCase().trim()).filter(Boolean);
  if (!list.length) return false;
  const h = String(host || '').toLowerCase().trim().replace(/^www\./, '');
  if (!h) return false;
  return list.some((d) => h === d || (cfg.allowSubdomains !== false && h.endsWith('.' + d)));
}
// Modelo único de tarefa (usado pelo app e pela camada do mapa)
function normalizeTask(t) {
  if (!t || typeof t !== 'object') return null;
  const p = Math.max(0, Math.min(100, Math.round(+t.progress || 0)));
  return { ...t, on: !!t.on, progress: p, owner: t.owner || '', due: t.due || '', start: t.start || '', priority: ['p1', 'p2', 'p3'].includes(t.priority) ? t.priority : '', archived: !!t.archived, boardId: t.boardId || null, cardId: t.cardId || null };
}
function migrateMapTasks(m) {
  if (!m || !m.nodes) return m; let changed = false; const nodes = {};
  for (const [id, n] of Object.entries(m.nodes)) { if (n && n.task) { nodes[id] = { ...n, task: normalizeTask(n.task) }; changed = true; } else nodes[id] = n; }
  return changed ? { ...m, nodes } : m;
}
function taskState(task) {
  if (!task || !task.on) return 'none';
  if (task.archived) return 'archived';
  const p = task.progress || 0;
  return p >= 100 ? 'done' : p >= 50 ? 'almost' : p > 0 ? 'doing' : 'todo';
}
function isOverdue(task, now = new Date()) {
  if (!task || !task.on || !task.due || task.archived || (task.progress || 0) >= 100) return false;
  const d = new Date(task.due + 'T23:59:59'); return !isNaN(d) && d < now;
}
const TASK_COLORS = { todo: '#a1a1aa', doing: '#2f6fdb', almost: '#d9a300', done: '#2f9e44', archived: '#71717a' };
const TASK_LABELS = { todo: 'não iniciada', doing: 'em andamento', almost: 'quase lá', done: 'concluída', archived: 'arquivada' };
const PRIORITY_COLORS = { p1: '#c62828', p2: '#d9730d', p3: '#2f6fdb' };
const OVERDUE_COLOR = '#d92d20';
function taskAgg(nodes, kidsOf, id) {
  let total = 0, done = 0, sum = 0;
  const walk = (nid) => { (kidsOf[nid] || []).forEach((k) => { const n = nodes[k.id] || nodes[k]; if (!n) return;
    if (n.task && n.task.on && !n.task.archived) { total++; sum += n.task.progress || 0; if ((n.task.progress || 0) >= 100) done++; }
    walk(n.id); }); };
  walk(id);
  return total ? { total, done, avg: Math.round(sum / total) } : null;
}

Object.defineProperty(exports,'TEMPLATES',{enumerable:true,get:()=>TEMPLATES});
Object.defineProperty(exports,'parseOutline',{enumerable:true,get:()=>parseOutline});
Object.defineProperty(exports,'rowsToNodes',{enumerable:true,get:()=>rowsToNodes});
Object.defineProperty(exports,'toMarkdown',{enumerable:true,get:()=>toMarkdown});
Object.defineProperty(exports,'toText',{enumerable:true,get:()=>toText});
Object.defineProperty(exports,'download',{enumerable:true,get:()=>download});
Object.defineProperty(exports,'slug',{enumerable:true,get:()=>slug});
Object.defineProperty(exports,'letrasDoDesenho',{enumerable:true,get:()=>letrasDoDesenho});
Object.defineProperty(exports,'esperarLetras',{enumerable:true,get:()=>esperarLetras});
Object.defineProperty(exports,'renderCanvas',{enumerable:true,get:()=>renderCanvas});
Object.defineProperty(exports,'printImage',{enumerable:true,get:()=>printImage});
Object.defineProperty(exports,'sidePoint',{enumerable:true,get:()=>sidePoint});
Object.defineProperty(exports,'nearestSide',{enumerable:true,get:()=>nearestSide});
Object.defineProperty(exports,'connGeom',{enumerable:true,get:()=>connGeom});
Object.defineProperty(exports,'connPath',{enumerable:true,get:()=>connPath});
Object.defineProperty(exports,'aiGenerate',{enumerable:true,get:()=>aiGenerate});
Object.defineProperty(exports,'aiExpand',{enumerable:true,get:()=>aiExpand});
Object.defineProperty(exports,'aiShorten',{enumerable:true,get:()=>aiShorten});
Object.defineProperty(exports,'aiNote',{enumerable:true,get:()=>aiNote});
Object.defineProperty(exports,'aiGroup',{enumerable:true,get:()=>aiGroup});
Object.defineProperty(exports,'aiTidy',{enumerable:true,get:()=>aiTidy});
Object.defineProperty(exports,'aiBalance',{enumerable:true,get:()=>aiBalance});
Object.defineProperty(exports,'embedHostAllowed',{enumerable:true,get:()=>embedHostAllowed});
Object.defineProperty(exports,'normalizeTask',{enumerable:true,get:()=>normalizeTask});
Object.defineProperty(exports,'migrateMapTasks',{enumerable:true,get:()=>migrateMapTasks});
Object.defineProperty(exports,'taskState',{enumerable:true,get:()=>taskState});
Object.defineProperty(exports,'isOverdue',{enumerable:true,get:()=>isOverdue});
Object.defineProperty(exports,'TASK_COLORS',{enumerable:true,get:()=>TASK_COLORS});
Object.defineProperty(exports,'TASK_LABELS',{enumerable:true,get:()=>TASK_LABELS});
Object.defineProperty(exports,'PRIORITY_COLORS',{enumerable:true,get:()=>PRIORITY_COLORS});
Object.defineProperty(exports,'OVERDUE_COLOR',{enumerable:true,get:()=>OVERDUE_COLOR});
Object.defineProperty(exports,'taskAgg',{enumerable:true,get:()=>taskAgg});

})(__m['lib/features.js']);
__m['lib/exportDocs.js'] = {};
(function(exports){
// Formatos de exportação além de PNG/Markdown/Texto (que já vivem em features.js).
const { makeZip } = __m['lib/zip.js'];
const { toMarkdown } = __m['lib/features.js'];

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

function toOPML(m, opts = {}) {
  const sub = subset(m, opts);
  const attrOf = (n) => { const a = [`text="${esc(plain(n.text))}"`]; if (opts.notes !== false && n.note) a.push(`_note="${esc(n.note)}"`); return a.join(' '); };
  const walk = (id, depth) => {
    const n = sub.nodes[id]; const kids = kidsOf(sub.nodes, id); const pad = '  '.repeat(depth);
    if (!kids.length) return `${pad}<outline ${attrOf(n)}/>`;
    return `${pad}<outline ${attrOf(n)}>\n${kids.map((k) => walk(k.id, depth + 1)).join('\n')}\n${pad}</outline>`;
  };
  return `<?xml version="1.0" encoding="UTF-8"?>\n<opml version="2.0"><head><title>${esc(plain(m.title))}</title></head><body>\n${walk(sub.rootId, 1)}\n</body></opml>\n`;
}

function toFreemind(m, opts = {}) {
  const sub = subset(m, opts);
  const walk = (id) => {
    const n = sub.nodes[id]; const kids = kidsOf(sub.nodes, id);
    const note = opts.notes !== false && n.note ? `<richcontent TYPE="NOTE"><html><body>${n.note.split('\n').map((l) => `<p>${esc(l)}</p>`).join('')}</body></html></richcontent>` : '';
    return `<node TEXT="${esc(plain(n.text))}"${n.color ? ` COLOR="${n.color}"` : ''}>${note}${kids.map((k) => walk(k.id)).join('')}</node>`;
  };
  return `<map version="1.0.1">\n${walk(sub.rootId)}\n</map>\n`;
}

function toRamificaJson(m, opts = {}) {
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
function docxBlob(m, opts = {}) {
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
function xlsxBlob(m, opts = {}) {
  const sub = subset(m, opts); const rows = rowsOf(sub);
  const bo = opts.boardOf || (() => ['', '']);
  const header = ['Nível', 'Texto', 'Tarefa', 'Responsável', 'Prazo', 'Progresso (%)', 'Prioridade', 'Quadro', 'Coluna', 'Nota'];
  const data = rows.map((r) => { const t = r.n.task; const q = t && t.on ? bo(r.n) : ['', ''];
    return [r.depth, plain(r.n.text), t && t.on ? 'Sim' : 'Não', (t && t.owner) || '', (t && t.due) || '', t && t.on ? (t.progress || 0) : '', t && t.priority ? t.priority.toUpperCase() : '', q[0], q[1], opts.notes !== false ? (r.n.note || '').replace(/\n/g, ' ') : ''];
  });
  return tableXlsx(header, data, 'Mapa');
}

function tableXlsx(header, data, sheetName) {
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
function xmindBlob(m, opts = {}) {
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

function textbundleBlob(m, opts = {}, name = 'mapa') {
  const md = toMarkdown(m, opts);
  const info = { version: 2, type: 'net.daringfireball.markdown', creatorIdentifier: 'app.ramifica' };
  const base = `${name}.textbundle`;
  return makeZip([{ name: `${base}/text.md`, data: md }, { name: `${base}/info.json`, data: JSON.stringify(info, null, 2) }]);
}

function htmlStandalone(m, pngDataUrl, opts = {}) {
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
function toSVG(m, lay, S, SS, FE, opts = {}) {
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

Object.defineProperty(exports,'toOPML',{enumerable:true,get:()=>toOPML});
Object.defineProperty(exports,'toFreemind',{enumerable:true,get:()=>toFreemind});
Object.defineProperty(exports,'toRamificaJson',{enumerable:true,get:()=>toRamificaJson});
Object.defineProperty(exports,'docxBlob',{enumerable:true,get:()=>docxBlob});
Object.defineProperty(exports,'xlsxBlob',{enumerable:true,get:()=>xlsxBlob});
Object.defineProperty(exports,'tableXlsx',{enumerable:true,get:()=>tableXlsx});
Object.defineProperty(exports,'xmindBlob',{enumerable:true,get:()=>xmindBlob});
Object.defineProperty(exports,'textbundleBlob',{enumerable:true,get:()=>textbundleBlob});
Object.defineProperty(exports,'htmlStandalone',{enumerable:true,get:()=>htmlStandalone});
Object.defineProperty(exports,'toSVG',{enumerable:true,get:()=>toSVG});

})(__m['lib/exportDocs.js']);
__m['lib/quadro-dados.js'] = {};
(function(exports){
// Os quadros no navegador: a leitura e a gravação pela Guarda (a mesma dos mapas), o que a tela `quadro` e os ganchos
// `quadros` e `acoes-do-quadro` repartem, e as contas puras da ligação entre o cartão e a ideia.
// Um quadro é uma linha de `mapas` (o dado é o JSON do protótipo, `kind: 'board'`); a Guarda não sabe a diferença: a versão
// lida, o choque e a "(cópia deste aparelho)" são os do mapa. Só o dono vê: a Guarda lê só os mapas da própria conta.
const { addCard, emptyOwn, makeBoard } = __m['lib/boards.js'];
const F = __m['lib/features.js'];
const { camposDoVisual } = __m['lib/visual-guardado.js'];

const CHAVES_DA_TAREFA = ['owner', 'due', 'start', 'priority', 'progress', 'progressManual', 'prevProgress', 'checklist', 'subtasks', 'time', 'watchers'];

function uid(prefixo) {
  try { if (typeof crypto !== 'undefined' && crypto.randomUUID && prefixo === 'bd') return crypto.randomUUID(); } catch (e) { /* cai no sorteio */ }
  return prefixo + '_' + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
}

/** O que a tela e os ganchos repartem. `estado`: vazio, carregando, pronta ou falha. */
const loja = { estado: 'vazio', erro: null, G: null, quadros: [], mapas: [], versoes: {}, pedido: null, carregando: null, v: 0 };
const ouvintes = new Set();
function aoMudar(fn) { ouvintes.add(fn); return () => { ouvintes.delete(fn); }; }
function avisar() { loja.v++; for (const o of [...ouvintes]) { try { o(loja.v); } catch (e) { /* um ouvinte não derruba os outros */ } } }

/** Quem abre a tela `quadro` diz qual quadro (e qual cartão) antes de `apoio.ir('quadro')`; `irTela` do `index.html` não leva opções. */
function pedirAbertura(id, cartao) { loja.pedido = { id: String(id), cartao: cartao || null }; }
function aberturaPedida() { return loja.pedido; }

function normalizarQuadro(m, id, titulo) {
  const secoes = Array.isArray(m.sections) ? m.sections : [];
  return { ...m, id, kind: 'board', title: titulo != null ? titulo : m.title || '', sections: secoes, cards: Array.isArray(m.cards) ? m.cards : [], tags: Array.isArray(m.tags) ? m.tags : [], deletedAt: m.deletedAt || null };
}

/** Separa o que a Guarda trouxe: os quadros (kind board) e os mapas (para os cartões ligados). */
function separar(linhas) {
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
async function lerDaGuarda(G, segue = () => true) {
  for (let n = 0; ; n++) {
    let r; try { r = await G.entrar(); } catch (e) { r = { ok: false, erro: 'sem-rede' }; }
    if (!r || r.ok || r.mensagem !== 'leitura velha' || !segue()) return r;
    await new Promise((f) => setTimeout(f, Math.min(8000, 500 * 2 ** n)));
  }
}

/** Lê tudo pela Guarda. `forcar` lê de novo (depois de um choque). Nunca lança. */
function carregar(apoio, forcar) {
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

const quadroPorId = (id) => loja.quadros.find((q) => q.id === id) || null;
const quadrosVivos = () => loja.quadros.filter((q) => !q.naLixeira).sort((a, b) => (b.board.updatedAt || 0) - (a.board.updatedAt || 0));

/** Grava o quadro pela Guarda (a versão lida é a da última leitura; a Guarda segue a que ela mesma gravou). */
function salvarQuadro(apoio, id, board) {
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
function salvarMapa(apoio, mapa) {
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

function criarQuadro(apoio, modelo, { titulo, pasta, autor } = {}) {
  const b = makeBoard(modelo || 'kanban', uid, autor || '', pasta || null, titulo);
  return salvarQuadro(apoio, b.id, b);
}

/** Duplica: os cartões ligados viram soltos, com o conteúdo de agora. */
function duplicarQuadro(apoio, id, autor) {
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
function aplicarNaIdeia(mapa, nodeId, patch) {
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
function ligarIdeia(board, mapaId, nodeId, secaoId) {
  const secao = (board.sections || []).find((s) => s.id === secaoId) || (board.sections || [])[0]; if (!secao) return { board, card: null };
  const ja = (board.cards || []).find((c) => c.ref && c.ref.mapId === mapaId && c.ref.nodeId === nodeId); if (ja) return { board, card: ja };
  const b = addCard(board, secao.id, { ref: { mapId: mapaId, nodeId } }, uid, '');
  return { board: b, card: b.cards[b.cards.length - 1] };
}

/** O cartão sai do quadro. */
function tirarCartao(board, cardId) { return { ...board, cards: (board.cards || []).filter((c) => c.id !== cardId) }; }

/** Os quadros que têm cartão ligado à ideia (um só, na regra de hoje). */
function cartaoDaIdeia(mapaId, nodeId) {
  for (const q of loja.quadros) { if (q.naLixeira) continue; const c = (q.board.cards || []).find((x) => x.ref && x.ref.mapId === mapaId && x.ref.nodeId === nodeId); if (c) return { quadro: q, card: c }; }
  return null;
}

/** Com acesso: o ADM, ou plano e fim de hoje para frente. Sem a resposta, só olhar. */
async function temAcesso(apoio) {
  try {
    const r = await apoio.ramifica.acesso.meuAcesso();
    if (!r || !r.ok) return false;
    const a = r.valor; if (a.adm) return true;
    if (!a.plano) return false;
    return !a.fim || new Date(a.fim).getTime() >= Date.now();
  } catch (e) { return false; }
}

async function quemSou(apoio) {
  try { const s = await apoio.ramifica.entrada.sessaoAtual(); return s ? { nome: s.nome || String(s.email || '').split('@')[0], email: s.email || '' } : { nome: '', email: '' }; } catch (e) { return { nome: '', email: '' }; }
}

Object.defineProperty(exports,'uid',{enumerable:true,get:()=>uid});
Object.defineProperty(exports,'loja',{enumerable:true,get:()=>loja});
Object.defineProperty(exports,'aoMudar',{enumerable:true,get:()=>aoMudar});
Object.defineProperty(exports,'pedirAbertura',{enumerable:true,get:()=>pedirAbertura});
Object.defineProperty(exports,'aberturaPedida',{enumerable:true,get:()=>aberturaPedida});
Object.defineProperty(exports,'normalizarQuadro',{enumerable:true,get:()=>normalizarQuadro});
Object.defineProperty(exports,'separar',{enumerable:true,get:()=>separar});
Object.defineProperty(exports,'lerDaGuarda',{enumerable:true,get:()=>lerDaGuarda});
Object.defineProperty(exports,'carregar',{enumerable:true,get:()=>carregar});
Object.defineProperty(exports,'quadroPorId',{enumerable:true,get:()=>quadroPorId});
Object.defineProperty(exports,'quadrosVivos',{enumerable:true,get:()=>quadrosVivos});
Object.defineProperty(exports,'salvarQuadro',{enumerable:true,get:()=>salvarQuadro});
Object.defineProperty(exports,'salvarMapa',{enumerable:true,get:()=>salvarMapa});
Object.defineProperty(exports,'criarQuadro',{enumerable:true,get:()=>criarQuadro});
Object.defineProperty(exports,'duplicarQuadro',{enumerable:true,get:()=>duplicarQuadro});
Object.defineProperty(exports,'aplicarNaIdeia',{enumerable:true,get:()=>aplicarNaIdeia});
Object.defineProperty(exports,'ligarIdeia',{enumerable:true,get:()=>ligarIdeia});
Object.defineProperty(exports,'tirarCartao',{enumerable:true,get:()=>tirarCartao});
Object.defineProperty(exports,'cartaoDaIdeia',{enumerable:true,get:()=>cartaoDaIdeia});
Object.defineProperty(exports,'temAcesso',{enumerable:true,get:()=>temAcesso});
Object.defineProperty(exports,'quemSou',{enumerable:true,get:()=>quemSou});

})(__m['lib/quadro-dados.js']);
__m['components/telas/quadro.js'] = {};
(function(exports){
// Tela `quadro` (as tarefas em colunas; Camada 5). Página: .delta-11/experiencia/telas/quadro.md.
// Amostra: .delta-11/luz/amostras/camada-5/mapa/quadro.html (a aparência vem de quadro.css, tirada dela).
// O quadro é uma linha de `mapas` (kind board) e grava pela mesma Guarda dos mapas (lib/quadro-dados.js). Só o dono o vê: a Guarda
// lê só os mapas da própria conta, e um endereço de quadro que não é dela cai em "Este quadro não existe nesta conta.".
// apoio = { ramifica, ir(tela, opcoes), aviso(texto) }, como nas outras telas. JS puro com React.createElement.
// Qual quadro abrir: quem navega chama `pedirAbertura(id, cartao)` (lib/quadro-dados.js) antes de `apoio.ir('quadro')`.
const { pecasDoEditor } = __m['components/pecas/editor.js'];
const { addCard, addRelation, addSection, archiveCard, boardCsv, boardJson, boardRows, cardView, cardsOf, chkProgress, COL_COLORS, deleteCard, deleteSection, fmtDur, logCard, moveCard, moveSection, overLimit, REL_TYPES, removeRelation, runAutos, setCardTags, boardTags, timeTotal, updateCardOwn, updateSection, emptyOwn } = __m['lib/boards.js'];
const { criarPainelDoQuadro } = __m['components/telas/estilos-do-quadro.js'];
const { corDaColuna, estiloDaColuna, estiloDoQuadro, nomeDoEstiloDoQuadro } = __m['lib/estilo-quadro.js'];
const { mudarVisualDoQuadro } = __m['lib/visual-guardado.js'];
const { eCelular, vigiarCelular } = __m['lib/celular.js'];
const { tableXlsx } = __m['lib/exportDocs.js'];
const F = __m['lib/features.js'];
const { aberturaPedida, aoMudar, aplicarNaIdeia, carregar, loja, quadroPorId, quemSou, salvarMapa, salvarQuadro, tirarCartao, uid } = __m['lib/quadro-dados.js'];

const ligada = true;
/** `true` quando o endereço abre a tela (`/quadro`), mesmo sem sessão: o `index.html` olha o caminho ao abrir. */
const porEndereco = false;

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
    folha.href = 'quadro/quadro.css';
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

function criar(React, apoio) {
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

Object.defineProperty(exports,'ligada',{enumerable:true,get:()=>ligada});
Object.defineProperty(exports,'porEndereco',{enumerable:true,get:()=>porEndereco});
Object.defineProperty(exports,'criar',{enumerable:true,get:()=>criar});

})(__m['components/telas/quadro.js']);
window.RamificaQuadro = { criar: __m['components/telas/quadro.js'].criar, pedirAbertura: __m['lib/quadro-dados.js'].pedirAbertura, carregar: __m['lib/quadro-dados.js'].carregar }; })();