// Blueprint, no quadro. A marca é o desenho técnico do mapa: a ideia central em bloco branco no cabeçalho e a linha que sai da borda da
// coluna e chega em cada cartão com uma bolinha, também na Lista. O resto é um papel só: o cartão tem a cor da folha, e só o traço branco o desenha.
import { claridade, comAlfa, contraste, ler, legivel, misturar, sobre } from './pecas.js';

export const receita = ({ S, base }) => {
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
