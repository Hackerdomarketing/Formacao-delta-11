// Neon, no quadro. A marca é a luz do mapa: a faixa da coluna é um tubo aceso que banha o cabeçalho, e o cartão é preto, com um fio de cor e
// halo largo. Na Lista, onde onze halos cansariam, a luz fica numa barra na ponta esquerda.
import { avivar, claridade, comAlfa, contraste, ler, legivel, misturar, sobre, viveza } from './pecas.js';

export const receita = ({ S, faixa, base }) => {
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
