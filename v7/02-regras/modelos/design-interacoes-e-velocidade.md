# Base de consulta — interações e velocidade percebida
O PIXEL consulta quando a tela tem botões, campos, transições, carregamento ou sensação de lentidão; as regras gerais de tela estão em `design-de-interface.md`.

O que acontece entre o clique e o resultado define a qualidade percebida do produto. Se o produto já existe, sua identidade visual (fontes, cores, cantos, logomarca) fica intacta: os valores abaixo ajustam comportamento e tempo, nunca a aparência de marca.

---

## Os 6 estados de todo elemento interativo

### Botão com todos os estados

```css
.botao-primario {
  /* Estado padrão */
  background: var(--cor-acao-primaria);
  color: var(--cor-texto-invertido);
  padding: 12px 24px;
  border: none;
  border-radius: var(--raio-md);
  font-weight: 600;
  cursor: pointer;
  transition: all 150ms ease-out;
  position: relative;
}

/* Hover — mudança sutil */
.botao-primario:hover:not(:disabled) {
  background: var(--cor-acao-primaria-hover);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
}

/* Foco — contorno visível (obrigatório) */
.botao-primario:focus-visible {
  outline: 2px solid var(--cor-foco);
  outline-offset: 2px;
}

/* Pressionado — retorno tátil */
.botao-primario:active:not(:disabled) {
  transform: scale(0.97);
  box-shadow: none;
  transition-duration: 50ms;
}

/* Desabilitado — visualmente inativo */
.botao-primario:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  pointer-events: none; /* impede hover/foco fantasma */
}

/* Carregando — spinner interno */
.botao-primario[aria-busy="true"] {
  color: transparent; /* esconde o texto */
  pointer-events: none;
}
.botao-primario[aria-busy="true"]::after {
  content: "";
  position: absolute;
  width: 20px;
  height: 20px;
  top: 50%;
  left: 50%;
  margin: -10px 0 0 -10px;
  border: 2px solid var(--cor-texto-invertido);
  border-top-color: transparent;
  border-radius: 50%;
  animation: girar 600ms linear infinite;
}
@keyframes girar {
  to { transform: rotate(360deg); }
}
```

### Campo de texto com todos os estados

```css
.campo-input {
  /* Padrão */
  padding: 12px 16px;
  border: 1px solid var(--cor-borda);
  border-radius: var(--raio-md);
  background: var(--cor-fundo);
  font-size: var(--tipo-md);
  transition: border-color 150ms ease-out, box-shadow 150ms ease-out;
}

/* Hover */
.campo-input:hover:not(:disabled):not(:focus) {
  border-color: var(--cor-borda-forte);
}

/* Foco */
.campo-input:focus {
  outline: none;
  border-color: var(--cor-foco);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15);
}

/* Erro */
.campo-input[aria-invalid="true"] {
  border-color: var(--cor-perigo);
}
.campo-input[aria-invalid="true"]:focus {
  box-shadow: 0px 0px 0px 3px rgba(239, 68, 68, 0.15);
}

/* Desabilitado */
.campo-input:disabled {
  background: var(--cor-superficie);
  opacity: 0.6;
  cursor: not-allowed;
}
```

---

## Curvas de movimento (easing)

### As 4 curvas que cobrem 95% dos casos

```css
:root {
  /* Elemento aparecendo (fade in, slide in, scale up) */
  --ease-saida: cubic-bezier(0, 0, 0.2, 1);

  /* Elemento saindo (fade out, slide out, scale down) */
  --ease-entrada: cubic-bezier(0.4, 0, 1, 1);

  /* Elemento mudando de posição ou de estado */
  --ease-ambos: cubic-bezier(0.4, 0, 0.2, 1);

  /* Efeito de mola (botões, notificações) */
  --ease-bounce: cubic-bezier(0.34, 1.56, 0.64, 1);
}
```

### Qual curva escolher

Que tipo de movimento?

- Algo ENTRANDO na tela (modal, toast, dropdown): ease-out, que desacelera ao chegar. Duração de 200-300ms.
- Algo SAINDO da tela (fechar modal, dispensar aviso): ease-in, que acelera ao sair. Duração de 150-200ms; a saída é mais rápida que a entrada.
- Algo MUDANDO no lugar (cor, tamanho, posição): ease-in-out, suave nas duas pontas. Duração de 150-250ms.
- Retorno IMEDIATO (hover, clique, alternância): ease-out rápido. Duração de 100-150ms.
- Efeito DIVERTIDO (selo, notificação, sucesso): ease-bounce. Duração de 300-400ms, com moderação.

Regras gerais: nenhuma animação passa de 500ms (parece lenta); a curva linear não serve para movimento (soa robótica), só para barra de progresso.

### Duração por tipo de componente

| Componente | Duração | Justificativa |
|-----------|---------|---------------|
| Hover de botão | 100-150ms | Rápido, não pode atrasar o clique |
| Tooltip aparecendo | 200ms | Precisa ser percebido sem distrair |
| Dropdown abrindo | 200-250ms | A pessoa precisa ver o conteúdo chegando |
| Modal abrindo | 250-350ms | Troca de contexto, pede um momento |
| Barra lateral deslizando | 300-400ms | Movimento grande, o olho precisa acompanhar |
| Troca de página | 300-400ms | Mudança completa de contexto |
| Barra de progresso | linear | Única exceção: o progresso é constante |

Respeitar `prefers-reduced-motion`: com essa preferência ativa, desligar animações, transições e reprodução automática.

---

## Skeleton (esqueleto de carregamento)

### Regra central
O esqueleto tem a MESMA estrutura do layout final: cada bloco cinza corresponde a um elemento real, com mesma quantidade de linhas e mesma posição das imagens. Aparece em menos de 100ms após o clique ou a navegação. A pulsação é sutil (opacidade de 0.4 a 0.7 em ciclo): indica "carregando", não "quebrado". Nunca juntar esqueleto e spinner na mesma área.

### Esqueleto em CSS puro

```css
.skeleton {
  background: linear-gradient(
    90deg,
    var(--cor-superficie) 25%,
    var(--cor-superficie-elevada) 50%,
    var(--cor-superficie) 75%
  );
  background-size: 200% 100%;
  animation: pulsar 1.5s ease-in-out infinite;
  border-radius: var(--raio-sm);
}

@keyframes pulsar {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

/* Blocos com tamanhos que ESPELHAM o layout real */
.skeleton-titulo {
  width: 60%;
  height: 28px;         /* mesma altura do h2 real */
  margin-bottom: 12px;
}
.skeleton-texto {
  width: 100%;
  height: 16px;         /* mesma altura do parágrafo real */
  margin-bottom: 8px;
}
.skeleton-texto:last-child {
  width: 80%;           /* última linha mais curta, como no texto de verdade */
}
.skeleton-imagem {
  width: 100%;
  aspect-ratio: 16 / 9; /* mesma proporção da imagem real */
}
```

### Esqueleto, spinner ou nada

| Situação | Usar | Por quê |
|----------|------|---------|
| Lista de cartões carregando | Esqueleto | Mostra quantos itens virão e onde |
| Botão processando | Spinner DENTRO do botão | O botão já existe, só precisa mostrar o estado |
| Envio de arquivo | Barra de progresso | A pessoa precisa ver o percentual concluído |
| Navegação entre páginas | Esqueleto da página de destino | Troca completa de contexto |
| Ação instantânea (menos de 300ms) | NADA | Loading abaixo de 300ms parece defeito |

Conteúdo visível sem rolar deve carregar em menos de 1 segundo; 53% das pessoas abandonam se a espera passa de 3 segundos.

---

## Interface otimista (optimistic UI)

A ação é reversível E frequente?

- SIM (curtir, favoritar, marcar como lido, reordenar): aplicar IMEDIATAMENTE na tela, enviar ao servidor em segundo plano e, se falhar, reverter com o aviso "Não foi possível salvar".
- EM PARTE (editar texto, mudar configuração): aplicar na tela com um indicador sutil de "salvando...", depois confirmar com "Salvo" ou reverter com erro.
- NÃO (apagar, pagar, enviar mensagem irrecuperável): pedir confirmação antes, mostrar carregamento durante o processamento e confirmar o resultado.

### Padrão "reverter se falhar"

```javascript
// Exemplo: alternar favorito com interface otimista
async function alternarFavorito(item) {
  const estadoAnterior = item.favorito;

  // 1. Aplicar IMEDIATAMENTE
  item.favorito = !item.favorito;
  atualizarUI(item);

  try {
    // 2. Sincronizar com o servidor
    await api.atualizarFavorito(item.id, item.favorito);
  } catch (erro) {
    // 3. Reverter se falhar
    item.favorito = estadoAnterior;
    atualizarUI(item);
    mostrarToast("Não foi possível salvar. Tente novamente.");
  }
}
```

---

## Prevenção de salto de layout (CLS)

### Imagens: sempre reservar espaço

```html
<!-- CERTO: espaço reservado antes do carregamento -->
<img src="foto.jpg" width="800" height="450" alt="...">
<!-- OU com aspect-ratio -->
<img src="foto.jpg" style="aspect-ratio: 16/9; width: 100%;" alt="...">

<!-- ERRADO: sem dimensões, o layout pula quando a imagem chega -->
<img src="foto.jpg" alt="...">
```

### Fontes da web

```css
@font-face {
  font-family: "MinhaFonte";
  src: url("/fontes/minha-fonte.woff2") format("woff2");
  font-display: swap;           /* mostra o texto já, com a fonte reserva */
  size-adjust: 100%;            /* ajustar se a reserva tem métricas diferentes */
  ascent-override: 90%;         /* reduz o salto de métricas */
}
```

### Conteúdo dinâmico: reservar espaço

```css
/* Área de anúncio ou incorporação com espaço reservado */
.espaco-reservado-ad {
  min-height: 250px;           /* tamanho conhecido do anúncio */
  background: var(--cor-superficie);
}

/* Contêiner de lista que vai crescer */
.lista-container {
  min-height: 400px;           /* evita que o rodapé pule quando os itens chegam */
}
```

### Carregamento preguiçoso: só abaixo da dobra

```html
<!-- Imagem acima da dobra: carregar NA HORA -->
<img src="hero.jpg" fetchpriority="high" alt="...">

<!-- Imagem abaixo da dobra: carregamento preguiçoso -->
<img src="foto-secao-3.jpg" loading="lazy" alt="...">
```
