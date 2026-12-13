# Base de consulta — tokens e sistemas de design
Lida quando a tela precisa de escala de tipo, espaçamento, cores com significado ou nomes de variáveis; o apoio geral fica em `design-de-interface.md`.

Produto já existente mantém o próprio visual: tipografia, paleta, arredondamento e logomarca ficam intactos. Os números e exemplos abaixo servem a produto novo ou ajudam a entender o sistema que o produto tem.

Um sistema de design é uma linguagem visual; os tokens são as palavras dessa linguagem.

---

## Escala tipográfica calculada

### Como construir
1. Escolha a base (padrão: 16px).
2. Escolha uma razão de escala (os exemplos usam 1.250, a "terça maior").
3. Calcule: `tamanho = base * razão^nível`.

### Tabela pronta para a razão 1.250

| Nível | Cálculo | Resultado | Uso |
|-------|---------|-----------|-----|
| -2 | 16 / 1.25^2 | 10px (0.625rem) | Legendas, selos pequenos |
| -1 | 16 / 1.25 | 13px (0.8125rem) | Texto auxiliar, horários |
| 0 (base) | 16 | 16px (1rem) | Corpo do texto |
| 1 | 16 * 1.25 | 20px (1.25rem) | Subtítulos, rótulos em destaque |
| 2 | 16 * 1.25^2 | 25px (1.5625rem) | Títulos de seção (h3) |
| 3 | 16 * 1.25^3 | 31px (1.953rem) | Títulos de página (h2) |
| 4 | 16 * 1.25^4 | 39px (2.441rem) | Destaque principal, título maior (h1) |

### Em variáveis CSS

```css
:root {
  --tipo-escala: 1.25;
  --tipo-base: 1rem;
  --tipo-sm: calc(var(--tipo-base) / var(--tipo-escala));
  --tipo-xs: calc(var(--tipo-sm) / var(--tipo-escala));
  --tipo-md: var(--tipo-base);
  /* cada passo acima do corpo multiplica o anterior pela razão */
  --tipo-lg: calc(var(--tipo-md) * var(--tipo-escala));
  --tipo-xl: calc(var(--tipo-lg) * var(--tipo-escala));
  --tipo-2xl: calc(var(--tipo-xl) * var(--tipo-escala));
  --tipo-3xl: calc(var(--tipo-2xl) * var(--tipo-escala));
}
```

### Altura de linha por tamanho

| Tamanho | Altura de linha | Motivo |
|---------|-----------------|--------|
| xs-sm (10-13px) | 1.5-1.6 | Letra pequena pede mais ar para ser lida |
| md (16px) | 1.5 | Leitura confortável |
| lg (20px) | 1.4 | Com 1.5 já começa a ficar solto demais |
| xl-2xl (25-31px) | 1.2-1.3 | Título não é leitura longa |
| 3xl em diante (39px+) | 1.1-1.2 | Texto de impacto, bem justo |

### Pesos recomendados
No máximo 3 pesos por projeto:
- 400 (regular): corpo do texto.
- 600 (semi-negrito): destaques, rótulos, subtítulos.
- 700 (negrito): títulos e botões de ação.

Passar de 3 pesos pesa no carregamento da fonte e embaralha a hierarquia.

---

## Escala de espaçamento: qual passo usar onde

### Regra de ouro
- DENTRO de um componente: passos pequenos (4, 8, 12).
- ENTRE componentes: passos médios (16, 24).
- ENTRE seções: passos grandes (32, 48, 64).

### Exemplos

```css
/* Botão: espaço interno mínimo */
.botao {
  padding: 12px 24px;       /* vertical 12px, horizontal 24px */
  gap: 8px;                 /* entre ícone e texto */
}

/* Card: componente com partes internas */
.card {
  padding: 24px;            /* respiro interno */
  gap: 16px;                /* entre os elementos do card */
}

/* Campo com rótulo */
.campo {
  gap: 4px;                 /* entre rótulo e campo: o mínimo */
}

/* Grupo de campos do formulário */
.formulario {
  gap: 16px;                /* entre campos que se relacionam */
}

/* Seções da página */
.secao {
  padding: 48px 0;          /* respiro vertical entre seções */
}

/* Faixa de abertura da página */
.hero {
  padding: 96px 0;          /* respiro máximo, para dar impacto */
}
```

### Cantos arredondados: escala coerente

```css
:root {
  --raio-sm: 4px;      /* selos, etiquetas, chips */
  --raio-md: 8px;      /* botões, campos */
  --raio-lg: 12px;     /* cards, janelas */
  --raio-xl: 16px;     /* contêineres grandes */
  --raio-full: 9999px; /* pílulas, avatares redondos */
}
```

---

## Sistema de cores com significado

### Estrutura em 3 níveis

**Nível 1, primitivos (a paleta crua):**
```css
:root {
  --azul-50: #eff6ff;
  --azul-100: #dbeafe;
  --azul-500: #3b82f6;
  --azul-600: #2563eb;
  --azul-700: #1d4ed8;
  /* ... vermelho, verde, amarelo, cinza ... */
}
```

**Nível 2, semânticos (o significado):**
```css
:root {
  /* Ações */
  --cor-acao-primaria: var(--azul-600);
  --cor-acao-primaria-hover: var(--azul-700);
  --cor-acao-secundaria: transparent;
  --cor-acao-secundaria-borda: var(--cinza-300);

  /* Retorno ao usuário */
  --cor-sucesso: var(--verde-600);
  --cor-sucesso-fundo: var(--verde-50);
  --cor-aviso: var(--amarelo-600);
  --cor-aviso-fundo: var(--amarelo-50);
  --cor-perigo: var(--vermelho-600);
  --cor-perigo-fundo: var(--vermelho-50);
  --cor-info: var(--azul-600);
  --cor-info-fundo: var(--azul-50);

  /* Superfícies */
  --cor-fundo: var(--branco);
  --cor-superficie: var(--cinza-50);
  --cor-superficie-elevada: var(--branco);
  --cor-borda: var(--cinza-200);
  --cor-borda-forte: var(--cinza-300);

  /* Texto */
  --cor-texto-primario: var(--cinza-900);
  --cor-texto-secundario: var(--cinza-600);
  --cor-texto-terciario: var(--cinza-500); /* CONFERIR 4.5:1 */
  --cor-texto-invertido: var(--branco);

  /* Foco */
  --cor-foco: var(--azul-500);
}
```

**Nível 3, de componente (o específico):**
```css
:root {
  --botao-primario-fundo: var(--cor-acao-primaria);
  --botao-primario-texto: var(--cor-texto-invertido);
  --botao-primario-hover: var(--cor-acao-primaria-hover);

  --input-fundo: var(--cor-fundo);
  --input-borda: var(--cor-borda);
  --input-borda-foco: var(--cor-foco);
  --input-erro-borda: var(--cor-perigo);
}
```

### Por que 3 níveis
- Trocar a cor principal de azul para roxo mexe só no nível 2 (`--cor-acao-primaria: var(--roxo-600)`).
- Criar um tema escuro mexe só no nível 2 (superfícies e textos invertidos).
- Ajustar um único componente mexe só no nível 3, sem tocar no resto do sistema.

### Tema escuro: inversão semântica

```css
[data-tema="escuro"] {
  --cor-fundo: var(--cinza-900);
  --cor-superficie: var(--cinza-800);
  --cor-superficie-elevada: var(--cinza-700);
  --cor-borda: var(--cinza-600);
  --cor-texto-primario: var(--cinza-50);
  --cor-texto-secundario: var(--cinza-300);
  --cor-texto-terciario: var(--cinza-400);
  /* Ações e retorno ao usuário: em geral ficam como estão */
}
```

---

## Nomes de tokens: certo e errado

| Errado | Certo | Motivo |
|--------|-------|--------|
| `--azul-500` no CSS do componente | `--cor-acao-primaria` | Se o azul virar roxo, nenhum componente precisa ser editado |
| `--texto-cinza` | `--cor-texto-secundario` | "Cinza" descreve aparência; "secundário" descreve função |
| `--espacamento-17` | `--espaco-4` (= 16px) | 17px não pertence à escala; 4 é a posição na escala |
| `--grande` | `--tipo-xl` | "Grande" é relativo e ambíguo; "xl" tem lugar na escala |
| `--botao-cor-azul-claro` | `--botao-hover-fundo` | Descreva o ESTADO, não a COR |

### Padrão de nomes recomendado

```
--[categoria]-[propriedade]-[variante]-[estado]

Exemplos:
--cor-acao-primaria
--cor-acao-primaria-hover
--cor-texto-secundario
--tipo-xl
--espaco-6
--raio-md
--sombra-lg
```
