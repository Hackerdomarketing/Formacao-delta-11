// Café & caderno, no quadro (da Comunidade, sobre Caderno). A marca é o grifo reto só no pé de cada linha do título, sobre ficha creme
// quadriculada, e o café: na divisória, no fundo das colunas, no grifo da cinza e na régua da Lista. O marca-texto cheio e o canto de caneta são do Caderno.
// Este arquivo é independente: para partir do que já existe em caderno.js, copie de lá e nunca o importe.
import { claridade, comAlfa, contraste, legivel, matiz, misturar, regua, sobre, tom, viveza } from './pecas.js';

const DE_MAO = ['caveat', 'kalam', 'patrick', 'amatic', 'marker', 'quill'];

export const receita = ({ S, cor, faixa, base }) => {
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
