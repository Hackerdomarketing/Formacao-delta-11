# Base de consulta — fluxos visuais e conversão
Consultada pelo PIXEL ao desenhar estados de tela (vazio, erro, carregando), formulário, etapas, botão de ação principal, preço ou prova social; o resto da teoria visual mora em `design-de-interface.md`.

Esta base cobre o tratamento VISUAL dos estados e a psicologia de conversão. Os cliques entre as telas estão no `fluxo.md` e no `tarefas.md` da Experiência, em `.delta-11/experiencia/`; o mapa de todas as telas, das decisões de cada ação e de todos os estados está em `design-estados-e-telas-completas.md`.

Em produto existente, a cara dele (fontes, cores, cantos, logomarca) não muda. As regras de conversão mexem na disposição e na hierarquia dos elementos, nunca na cara.

---

## Tratamento visual dos estados de tela

### Estado vazio (primeiro uso ou sem dados)

```html
<!-- Padrão: ilustração + texto-guia + botão de ação -->
<div class="estado-vazio">
  <img src="ilustracao-vazio.svg" alt="" aria-hidden="true"
       style="max-width: 200px; opacity: 0.7;">
  <h3>Nenhum projeto ainda</h3>
  <p>Crie seu primeiro projeto para começar a organizar suas ideias.</p>
  <button class="botao-primario">Criar primeiro projeto</button>
</div>
```

**Regras:**
- Ilustração leve, não pesada: comunica "começo", não "erro"
- O texto explica O QUE fazer, não apenas O QUE falta
- Um único botão de ação, a mais óbvia possível
- Tom otimista ("Comece sua jornada"), nunca derrotista ("Você não tem nada")

### Estado de carregamento

**Regra:** o esqueleto espelha o layout final; nada de spinner genérico no centro da tela.

```css
/* Esqueleto de cartão que corresponde ao cartão real */
.card-skeleton {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 24px;
  border-radius: var(--raio-lg);
  background: var(--cor-superficie-elevada);
}
.card-skeleton .imagem { aspect-ratio: 16/9; }
.card-skeleton .titulo { width: 70%; height: 24px; }
.card-skeleton .texto { width: 100%; height: 14px; }
.card-skeleton .texto-curto { width: 50%; height: 14px; }
```

### Estado de erro

```html
<div class="estado-erro" role="alert">
  <svg class="icone-erro" aria-hidden="true"><!-- ícone de alerta --></svg>
  <h3>Não conseguimos carregar seus dados</h3>
  <p>Pode ser uma instabilidade na conexão.</p>
  <button class="botao-primario" onclick="tentarNovamente()">
    Tentar novamente
  </button>
</div>
```

**Regras:**
- NUNCA mostrar código de erro (500, 404) para a pessoa
- NUNCA mostrar mensagem técnica ("TypeError: Cannot read property...")
- SEMPRE oferecer um caminho de recuperação ("Tentar novamente", "Voltar ao início")
- Tom: reconhecer o problema e dar a saída; não culpar quem usa

### Estado sem permissão

```html
<div class="estado-sem-permissao">
  <svg aria-hidden="true"><!-- ícone de cadeado --></svg>
  <h3>Você não tem acesso a esta página</h3>
  <p>Fale com o administrador do projeto para solicitar permissão.</p>
  <a href="/projetos" class="botao-secundario">Voltar aos meus projetos</a>
</div>
```

Explicar POR QUE não há acesso e como conseguir; nunca "403 Forbidden" nem tela vazia.

### Estado offline

```html
<div class="estado-offline" role="status">
  <svg aria-hidden="true"><!-- ícone de conexão --></svg>
  <p>Você está sem conexão. Mostrando dados salvos no aparelho.</p>
</div>
<!-- Mostrar os dados guardados logo abaixo, com indicação visual de "offline" -->
```

Nunca fingir que está online nem travar a tela.

---

## Divulgação progressiva (progressive disclosure)

Mostrar só o essencial; o detalhe avançado fica em "Ver mais", sanfonas ou abas.

### Qual padrão usar

| Situação | Padrão recomendado |
|----------|-------------------|
| Formulário com 8+ campos | Passo a passo (etapas com indicador de progresso) |
| Configurações básicas + avançadas | Sanfona (básico aberto, avançado fechado) |
| Lista com muitos itens | "Ver mais" (mostrar 5, expandir sob demanda) |
| Detalhes de um item | Expandir no próprio lugar ou modal |
| Tutorial ou primeiros passos | Dicas em sequência ou etapas numeradas |

### Passo a passo (formulário em etapas)

```html
<!-- Indicador de progresso -->
<div class="wizard-progresso" role="progressbar"
     aria-valuenow="2" aria-valuemin="1" aria-valuemax="4">
  <div class="etapa concluida">1. Dados pessoais</div>
  <div class="etapa atual">2. Endereço</div>
  <div class="etapa">3. Pagamento</div>
  <div class="etapa">4. Confirmação</div>
</div>
```

**Regras:**
- No máximo 5 etapas (ideal: 3 ou 4)
- Permitir voltar às etapas anteriores sem perder o que foi preenchido
- Resumo na última etapa, antes de confirmar
- Validar CADA etapa antes de avançar, sem acumular erros para o fim

### Sanfona (accordion)

```css
/* Fechada: só o título aparece */
.accordion-item .conteudo {
  max-height: 0;
  overflow: hidden;
  transition: max-height 250ms ease-out;
}

/* Aberta */
.accordion-item.aberto .conteudo {
  max-height: 500px; /* ou usar JavaScript para a altura real */
}
```

---

## Hierarquia dos botões de ação (CTA)

### Regra de uma tela visível

Dentro do que aparece sem rolar, deve haver:
- **1 botão primário**: a ação mais importante, o elemento de maior destaque da tela
- **0 a 2 botões secundários**: ações alternativas, visualmente subordinadas
- **0 ou mais terciários**: links de texto, trilha de navegação

### Diferença visual

```css
/* Primário: cheio, cor forte, destaque máximo */
.cta-primario {
  color: var(--cor-texto-invertido);
  background: var(--cor-acao-primaria);
  padding: 16px 32px;
  font-size: var(--tipo-lg);
  font-weight: 700;
  border-radius: var(--raio-md);
  border: none;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

/* Secundário: só contorno, menos destaque */
.cta-secundario {
  background: transparent;
  color: var(--cor-acao-primaria);
  font-size: var(--tipo-md);
  font-weight: 600;
  padding: 12px 24px;
  border: 1px solid var(--cor-acao-primaria);
  border-radius: var(--raio-md);
}

/* Terciário: texto puro sublinhado */
.cta-terciario {
  background: none;
  border: none;
  color: var(--cor-acao-primaria);
  text-decoration: underline;
  font-size: var(--tipo-md);
  padding: 4px 0;
}
```

### Texto do botão: verbo + benefício

| Errado | Certo | Por quê |
|--------|-------|---------|
| Enviar | Criar minha conta | Benefício claro |
| Submit | Salvar meu progresso | Resultado da ação |
| Clique aqui | Começar grátis | Incentivo + ação |
| Saiba mais | Ver como funciona | Expectativa concreta |
| OK | Confirmar exclusão | Especificidade da ação |

---

## Prova social: onde posicionar

Ordem da página, de cima para baixo:

1. HERO: proposta de valor principal.
2. LOGOS DE CLIENTES ("Usado por 500+ empresas"): logo abaixo do hero.
3. COMO FUNCIONA: 3 passos.
4. DEPOIMENTOS ("Aumentei vendas em 40%"): após a explicação, antes do botão.
5. BOTÃO PRINCIPAL ("Começar agora").
6. NÚMEROS ("10.000 usuários | 4.8/5 estrelas"): reforço antes do rodapé.

Função da prova social: reduzir a incerteza no instante exato em que ela aparece. Números como "10.000+ usuários" ficam perto do topo, visíveis sem rolar.

### Regras visuais

- Depoimento com FOTO real + nome + cargo é 3x mais crível que texto anônimo
- Logos em cinza ou monocromático (não coloridos), para não competir com o botão principal
- Números grandes: fonte de 2 a 3 vezes o texto normal, peso 700
- Vídeo de depoimento vale mais que texto, quando possível

---

## Redução de atrito: checklist

Cada campo a mais num formulário reduz a conversão em 10 a 15%.

### Formulários

- [ ] No máximo 4 campos no cadastro inicial (nome, e-mail, senha, confirmar OU login social)
- [ ] Rótulo acima do campo (não dentro como placeholder, que some ao digitar)
- [ ] Validação em tempo real, sem esperar o envio
- [ ] Mensagem de erro logo abaixo do campo afetado, não no topo da página
- [ ] Preenchimento automático ligado (`autocomplete="email"`, `autocomplete="name"`)
- [ ] Máscara para telefone, CPF e cartão (formatação automática)
- [ ] Botão de mostrar/esconder senha
- [ ] Acima de 5 campos: dividir em etapas

### Pagamento (checkout)

- [ ] Indicador de progresso (Passo 1 de 3)
- [ ] Resumo do pedido visível em todas as etapas
- [ ] Permitir editar sem voltar ao início
- [ ] Opção de comprar como convidado, sem forçar cadastro
- [ ] Selos de segurança perto do campo do cartão
- [ ] Valor total sempre visível

### Geral

- [ ] Links e botões com área de clique generosa (44px ou mais no celular)
- [ ] Trilha de navegação ou "Voltar" em todas as páginas internas
- [ ] Desfazer disponível para ações destrutivas (ex.: "Apagado. Desfazer?")
- [ ] Rascunhos salvos automaticamente em formulários longos

---

## Ancoragem visual

### Tabela de preços com plano em destaque

```css
/* Plano recomendado: maior, borda colorida, selo */
.plano-destaque {
  transform: scale(1.05);
  border: 2px solid var(--cor-acao-primaria);
  position: relative;
  z-index: 1;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
}
.plano-destaque::before {
  content: "Mais popular";
  position: absolute;
  top: -12px;
  left: 50%;
  transform: translateX(-50%);
  color: white;
  background: var(--cor-acao-primaria);
  padding: 4px 16px;
  border-radius: var(--raio-full);
  font-size: var(--tipo-sm);
  font-weight: 600;
}

/* Planos comuns: menores, sem destaque */
.plano-normal {
  border: 1px solid var(--cor-borda);
}
```

### Preço com desconto

O preço original riscado ao lado do atual cria a percepção de ganho. Mostrar a economia em valor absoluto E em percentual.

```html
<!-- O preço original serve de âncora e cria referência de valor -->
<div class="preco">
  <span class="preco-original">R$ 297/mês</span>
  <span class="preco-atual">R$ 197/mês</span>
  <span class="economia">Economize R$ 1.200/ano (34% OFF)</span>
</div>
```

```css
.preco-original {
  text-decoration: line-through;
  color: var(--cor-texto-terciario);
  font-size: var(--tipo-sm);
}
.preco-atual {
  color: var(--cor-texto-primario);
  font-size: var(--tipo-2xl);
  font-weight: 700;
}
.economia {
  color: var(--cor-sucesso);
  font-weight: 600;
  font-size: var(--tipo-sm);
}
```
