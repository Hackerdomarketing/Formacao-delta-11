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

export function pecasDoEditor(React) {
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
