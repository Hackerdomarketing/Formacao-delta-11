// Planta baixa, no quadro (da Comunidade, sobre Blueprint). A marca é a cota do arquiteto: embaixo do nome da coluna, uma linha com seta nas
// duas pontas e um risquinho em pé em cada extremo, na largura exata dos cartões; na Lista, embaixo dos nomes, na largura das linhas. O resto é
// um papel só: a coluna e o cartão têm a cor da folha, e quem os desenha é o traço.
import { avivar, comAlfa, contraste, distancia, ler, legivel, misturar, sobre, viveza } from './pecas.js';

export const receita = ({ S, base }) => {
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
