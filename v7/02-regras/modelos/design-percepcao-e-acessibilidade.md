# Base de consulta — percepção e acessibilidade
Lida quando a tela tem problema de leitura, agrupamento, contraste, foco ou teclado; o texto geral de desenho fica em `design-de-interface.md`.

Acessibilidade é percepção aplicada: uma garante que o desenho funciona para olhos treinados, a outra garante que funciona para todos os olhos.

---

## Gestalt: padrões em CSS

### Proximidade
Itens próximos são lidos como um grupo. Use `gap` e `margin` para marcar os grupos.

```css
/* CORRETO: grupo coeso, com separação clara */
.grupo-de-filtros {
  display: flex;
  gap: 8px;            /* dentro do grupo: perto */
}
.secao-de-filtros {
  margin-bottom: 24px; /* entre grupos: longe */
}

/* ERRADO: espaçamento uniforme, sem agrupamento visual */
.filtros > * {
  margin: 16px;        /* tudo igual = tudo solto */
}
```

### Similaridade
Itens com a mesma aparência são lidos como da mesma categoria.

```css
/* Ações primárias: mesma cor, tamanho e forma */
.botao-primario {
  background: var(--cor-acao-primaria);
  padding: 12px 24px;
  border-radius: 8px;
  font-weight: 600;
}
/* Ações secundárias: visivelmente diferentes da primária */
.botao-secundario {
  background: transparent;
  border: 1px solid var(--cor-borda);
  padding: 12px 24px;
  border-radius: 8px;
}
```

### Fechamento
O cérebro completa formas incompletas. Um fundo ou uma borda delimita o grupo.

```css
.card {
  background: var(--cor-superficie-elevada);
  border-radius: 12px;
  padding: 24px;
  /* a borda ou o fundo cria "fechamento": o cérebro lê como uma unidade */
}
```

### Continuidade
O olho segue linhas e alinhamentos; alinhar cria fluxo de leitura.

```css
.formulario {
  display: flex;
  flex-direction: column;
  gap: 16px;
  max-width: 400px;
  /* campos alinhados à esquerda: o olho desce naturalmente */
}
```

---

## Hierarquia visual: três níveis de destaque

```css
/* Nível 1: título ou chamada para ação, o que a pessoa DEVE ver primeiro */
.titulo-primario {
  font-size: 2rem;      /* o maior da escala */
  font-weight: 700;
  color: var(--cor-texto-primario);
  line-height: 1.2;
}

/* Nível 2: subtítulo ou informação de apoio ao nível 1 */
.texto-secundario {
  font-size: 1.125rem;
  color: var(--cor-texto-secundario); /* menos contraste que o primário */
  font-weight: 400;
  line-height: 1.5;
}

/* Nível 3: metadados, detalhes acessórios */
.texto-terciario {
  font-size: 0.875rem;
  line-height: 1.4;
  font-weight: 400;
  color: var(--cor-texto-terciario); /* CONFERIR contraste de 4.5:1 */
}
```

Atenção por contraste: o mais importante leva contraste alto (texto escuro em fundo claro); o menos importante leva contraste menor, mas texto funcional nunca fica abaixo de 4.5:1.

---

## WCAG: resumo para quem faz a tela

### Nível A (mínimo obrigatório)
- Todo conteúdo que não é texto tem alternativa em texto (`alt` nas imagens).
- O conteúdo se entende sem cor: não indique erro ou sucesso só com vermelho e verde; some um ícone ou um texto.
- Tudo é acessível pelo teclado.
- Sem armadilha de teclado: a tecla Tab entra e sai de qualquer componente.
- A página tem título descritivo (`<title>`).
- Links e botões têm texto que diz o destino ou a ação.

### Nível AA (recomendado para produção)
- Contraste do texto: 4.5:1 (normal) ou 3:1 (grande).
- O texto pode ser ampliado até 200% sem perder função.
- Texto real em vez de imagem de texto.
- Erros de formulário identificados e descritos em texto.
- Rótulos ligados aos campos (`<label for="...">` ou `aria-label`).
- Navegação coerente entre as páginas.

### Contraste: tabela rápida

| Tamanho | Tipo | Razão mínima | Onde conferir |
|---------|------|-------------|---------------|
| menor que 18px | Texto normal | 4.5:1 | verificador de contraste da WebAIM |
| 18px em negrito ou mais, ou 24px ou mais | Texto grande | 3:1 | DevTools, aba Accessibility |
| Qualquer | Bordas de campo e ícones funcionais | 3:1 | DevTools do Chrome |
| Qualquer | Texto decorativo, logomarcas | Sem exigência | — |

### Cinzas seguros sobre fundo branco (#fff)

| Papel | Hex | Razão | Uso |
|-------|-----|-------|-----|
| Texto primário | #111827 | 18.4:1 | Títulos, corpo do texto |
| Texto secundário | #374151 | 12.6:1 | Subtítulos, texto de apoio |
| Texto terciário | #6b7280 | 5.0:1 | Placeholders, metadados (é o LIMITE) |
| PERIGO, não usar em texto | #9ca3af | 3.0:1 | Só bordas e decoração |
| PERIGO, não usar em texto | #d1d5db | 1.8:1 | Só divisores visuais |

---

## Gestão de foco

### Contorno visível obrigatório

```css
/* Base: contorno visível em cada elemento interativo */
:focus-visible {
  outline-offset: 2px;
  outline: 2px solid var(--cor-foco);
}

/* NUNCA sem substituto: */
/* :focus { outline: none; }  <- PROIBIDO */

/* Para personalizar, troque por box-shadow */
.botao:focus-visible {
  outline: none;
  box-shadow: 0 0 0 3px var(--cor-foco);
}
```

### Ordem do foco

```html
<!-- Ordem visual = ordem do DOM = ordem do Tab -->
<header><!-- Tab 1: logo e navegação --></header>
<main><!-- Tab 2 até N: conteúdo --></main>
<footer><!-- Tab N+1: links do rodapé --></footer>

<!-- Se position, flex ou grid reordenam o visual,
     ajuste o tabindex OU mantenha a ordem lógica no DOM -->
```

### Link para pular ao conteúdo (obrigatório em página com navegação)

```html
<a href="#conteudo-principal" class="pular-para-conteudo">
  Pular para o conteúdo principal
</a>
```

```css
.pular-para-conteudo {
  position: absolute;
  top: -40px;
  left: 0;
  z-index: 100;
  padding: 8px 16px;
  background: var(--cor-acao-primaria);
  color: white;
}
.pular-para-conteudo:focus {
  top: 0; /* só aparece quando recebe foco pelo Tab */
}
```

---

## ARIA: regras essenciais

Regra de ouro: HTML semântico primeiro; ARIA só como último recurso.

| Necessidade | Use em HTML | Não use ARIA assim |
|-------------|-------------|--------------------|
| Botão | `<button>` | `<div role="button">` |
| Link | `<a href>` | `<span role="link">` |
| Campo | `<input>` + `<label>` | `<div aria-label>` |
| Lista | `<ul>` / `<ol>` | `<div role="list">` |
| Navegação | `<nav>` | `<div role="navigation">` |

Quando o ARIA é necessário:

```html
<!-- Ícone que funciona como botão (sem texto visível) -->
<button aria-label="Fechar janela">
  <svg><!-- ícone X --></svg>
</button>

<!-- Região que muda sozinha -->
<div aria-live="polite" aria-atomic="true">
  Item adicionado ao carrinho
</div>

<!-- Janela modal -->
<div role="dialog" aria-labelledby="titulo-modal" aria-modal="true">
  <h2 id="titulo-modal">Confirmar exclusão</h2>
</div>
```

---

## Movimento reduzido (prefers-reduced-motion)

```css
/* Animação normal para quem não tem restrição */
.elemento {
  transition: transform 250ms ease-out, opacity 250ms ease-out;
}

/* Desligar para quem pediu menos movimento */
@media (prefers-reduced-motion: reduce) {
  .elemento {
    transition: none;
  }

  /* OU reduzir ao extremo, em vez de remover */
  .elemento {
    transition-duration: 0.01ms;
  }
}
```

Vale para: transições e animações CSS (`@keyframes`), animações em JavaScript (GSAP, Framer Motion), reprodução automática de vídeo e carrossel, parallax e animações disparadas pela rolagem.
